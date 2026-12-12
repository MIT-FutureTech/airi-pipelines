from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from enum import StrEnum

from pydantic import BaseModel

from risk_repository.classify_pending.risks import REJECTED_ORIGIN
from risk_repository.merge.codings import (
    Coding,
    Disagreement,
    Review,
    Verdict,
    human_verdict,
)
from risk_repository.merge.documents import (
    SCREENING_DOC_TYPES,
    DocType,
    normalize_doi,
    public_url,
    short_authors,
)
from risk_repository.merge.evidence import EvidenceItem, parse_evidence
from risk_repository.merge.sources import (
    ExtractionRecord,
    ProductionDocument,
    RiskRecord,
    ScreenedPaper,
    StaffMember,
)
from risk_repository.merge.text import AnswerKey, TextQuestion, clean_text
from risk_repository.merge.tree import (
    PlacedNode,
    TreeNode,
    emptied_groups,
    ev_id,
    place_nodes,
)

SYSTEMATIC_REVIEW = "Yes"
UNRESOLVED_REVIEW_STATUS = "needs_discussion"
SECOND_SCREEN_EXCLUDE = "Exclude"


class Severity(StrEnum):
    BLOCKING = "blocking"
    WARNING = "warning"


class ProblemKind(StrEnum):
    SCREENING_UNRESOLVED = "screening unresolved"
    NO_QUICK_REF = "no QuickRef"
    NO_RISKS = "no risks"
    QUICK_REF_TAKEN = "QuickRef taken"
    UNKNOWN_DOC_TYPE = "unknown document type"
    EXTRACTOR_NOT_STAFF = "extractor not in Staff"
    UNCODED_LEAF = "uncoded leaf"
    DISAGREEMENT = "reviewers disagree"
    SETTLED_DISAGREEMENT = "disagreement settled"
    CODED_GROUP = "coded group"
    NOT_A_RISK = "not a risk"
    EMPTIED_GROUP = "group left empty"
    NO_DESCRIPTION = "no description"
    UNSTRUCTURED_EVIDENCE = "unstructured evidence"
    NO_LINK = "no DOI or URL"
    UNPARSED_AUTHORS = "unparsed authors"
    UNCHECKED_TEXT = "text not checked"


SEVERITIES = {
    ProblemKind.SCREENING_UNRESOLVED: Severity.BLOCKING,
    ProblemKind.NO_QUICK_REF: Severity.BLOCKING,
    ProblemKind.NO_RISKS: Severity.BLOCKING,
    ProblemKind.QUICK_REF_TAKEN: Severity.BLOCKING,
    ProblemKind.UNKNOWN_DOC_TYPE: Severity.BLOCKING,
    ProblemKind.EXTRACTOR_NOT_STAFF: Severity.BLOCKING,
    ProblemKind.UNCODED_LEAF: Severity.BLOCKING,
    ProblemKind.DISAGREEMENT: Severity.BLOCKING,
    ProblemKind.CODED_GROUP: Severity.BLOCKING,
    ProblemKind.SETTLED_DISAGREEMENT: Severity.WARNING,
    ProblemKind.NOT_A_RISK: Severity.WARNING,
    ProblemKind.EMPTIED_GROUP: Severity.WARNING,
    ProblemKind.NO_DESCRIPTION: Severity.WARNING,
    ProblemKind.UNSTRUCTURED_EVIDENCE: Severity.WARNING,
    ProblemKind.NO_LINK: Severity.WARNING,
    ProblemKind.UNPARSED_AUTHORS: Severity.WARNING,
    ProblemKind.UNCHECKED_TEXT: Severity.WARNING,
}


class Problem(BaseModel, frozen=True):
    """Something about a paper that needs a person's attention.

    `paper` is the paper's QuickRef, or its title if it has none. A blocking problem
    stops the paper from being copied; a warning does not.
    """

    paper: str
    readable_id: str | None
    kind: ProblemKind
    detail: str

    @property
    def severity(self) -> Severity:
        return SEVERITIES[self.kind]


class PlannedDocument(BaseModel, frozen=True):
    """A row for the production Documents table.

    `record_id` is set when an earlier run already copied the paper.
    """

    record_id: str | None
    quick_ref: str
    paper_id: int
    title: str
    authors: str
    authors_short: str
    published_date: date
    doi: str | None
    url: str | None
    doc_type: DocType | None
    extractor_ids: tuple[str, ...]
    systematic_review: str


class PlannedRisk(BaseModel, frozen=True):
    """A new row for the production AI Risk Database table.

    `questions` are the judgements about its name and description left to a person.
    """

    ev_id: str
    parent_ev_id: str | None
    quick_ref: str
    source_readable_id: str
    name: str
    description: str
    description_page: int | None
    additional_evidence: tuple[EvidenceItem, ...]
    is_leaf: bool
    coding: Coding | None
    questions: tuple[TextQuestion, ...]


class PaperPlan(BaseModel, frozen=True):
    document: PlannedDocument
    risks: tuple[PlannedRisk, ...]
    problems: tuple[Problem, ...]

    @property
    def is_blocked(self) -> bool:
        return any(problem.severity == Severity.BLOCKING for problem in self.problems)


class CandidatePaper(BaseModel, frozen=True):
    quick_ref: str
    screening: ScreenedPaper


def candidate_papers(
    screened: Iterable[ScreenedPaper],
    extractions: Iterable[ExtractionRecord],
) -> tuple[list[CandidatePaper], list[Problem]]:
    """Pair each screened paper with the QuickRef its extraction assigned it."""
    quick_refs = {
        screening_id: extraction.quick_ref
        for extraction in extractions
        for screening_id in extraction.screening_ids
    }
    candidates: list[CandidatePaper] = []
    problems: list[Problem] = []
    for paper in screened:
        if paper.record_id in quick_refs:
            candidates.append(
                CandidatePaper(quick_ref=quick_refs[paper.record_id], screening=paper)
            )
        else:
            problems.append(
                Problem(
                    paper=paper.title,
                    readable_id=None,
                    kind=ProblemKind.NO_QUICK_REF,
                    detail="Screened paper has no extraction record",
                )
            )
    candidates.sort(key=lambda candidate: candidate.quick_ref)
    return candidates, problems


def plan_merge(
    candidates: Sequence[CandidatePaper],
    *,
    risks: Iterable[RiskRecord],
    reviews: Iterable[Review],
    production_documents: Iterable[ProductionDocument],
    staff: Iterable[StaffMember],
    staff_aliases: Mapping[str, str],
    deciding_reviewer: str | None,
    text_answers: Mapping[AnswerKey, bool],
) -> list[PaperPlan]:
    """Plan the production rows for each new paper.

    PaperIDs continue from the highest in production, ready papers first and blocked
    ones after, each in the order given, so that copying only the ready papers leaves
    no gap. A paper an earlier run copied, recognised by its QuickRef and title, keeps
    its PaperID.
    """
    taken = {document.quick_ref: document for document in production_documents}
    first_new_paper_id = max(document.paper_id for document in taken.values()) + 1
    staff_ids = {member.name: member.record_id for member in staff}
    staff_ids |= _resolve_aliases(staff_aliases, staff_ids)
    risks_by_paper: dict[str, list[RiskRecord]] = defaultdict(list)
    for risk in risks:
        risks_by_paper[risk.quick_ref].append(risk)
    reviews_by_risk: dict[str, list[Review]] = defaultdict(list)
    for review in reviews:
        reviews_by_risk[review.risk_id].append(review)

    def plan_in_order(ordered: Iterable[CandidatePaper]) -> list[PaperPlan]:
        next_paper_id = first_new_paper_id
        plans: list[PaperPlan] = []
        for candidate in ordered:
            existing = taken.get(candidate.quick_ref)
            copied = (
                existing is not None and existing.title == candidate.screening.title
            )
            if existing is not None and copied:
                paper_id = existing.paper_id
            else:
                paper_id = next_paper_id
                next_paper_id += 1
            paper_risks = risks_by_paper[candidate.quick_ref]
            verdicts = {
                risk.record_id: human_verdict(
                    reviews_by_risk[risk.record_id],
                    deciding_reviewer=deciding_reviewer,
                )
                for risk in paper_risks
            }
            document, document_problems = _plan_document(
                candidate,
                record_id=existing.record_id if existing and copied else None,
                paper_id=paper_id,
                risks=paper_risks,
                staff_ids=staff_ids,
            )
            planned, risk_problems = _plan_risks(
                candidate.quick_ref,
                paper_id=paper_id,
                risks=paper_risks,
                verdicts=verdicts,
                text_answers=text_answers,
            )
            if existing is not None and not copied:
                document_problems.append(
                    Problem(
                        paper=candidate.quick_ref,
                        readable_id=None,
                        kind=ProblemKind.QUICK_REF_TAKEN,
                        detail=f"Production paper {existing.paper_id} already uses it",
                    )
                )
            plans.append(
                PaperPlan(
                    document=document,
                    risks=tuple(planned),
                    problems=(*document_problems, *risk_problems),
                )
            )
        return plans

    blocked = {
        plan.document.quick_ref for plan in plan_in_order(candidates) if plan.is_blocked
    }
    return plan_in_order(
        sorted(candidates, key=lambda candidate: candidate.quick_ref in blocked)
    )


def _resolve_aliases(
    aliases: Mapping[str, str],
    staff_ids: Mapping[str, str],
) -> dict[str, str]:
    unknown = sorted(name for name in aliases.values() if name not in staff_ids)
    if unknown:
        raise ValueError(f"Staff aliases name people not in Staff: {unknown}")
    return {alias: staff_ids[name] for alias, name in aliases.items()}


def _plan_document(
    candidate: CandidatePaper,
    *,
    record_id: str | None,
    paper_id: int,
    risks: Sequence[RiskRecord],
    staff_ids: Mapping[str, str],
) -> tuple[PlannedDocument, list[Problem]]:
    paper = candidate.screening
    problems: list[Problem] = []

    def report(kind: ProblemKind, detail: str) -> None:
        problems.append(
            Problem(
                paper=candidate.quick_ref,
                readable_id=None,
                kind=kind,
                detail=detail,
            )
        )

    if paper.first_review_status == UNRESOLVED_REVIEW_STATUS:
        report(ProblemKind.SCREENING_UNRESOLVED, "First screen needs discussion")
    if paper.second_decision == SECOND_SCREEN_EXCLUDE:
        report(ProblemKind.SCREENING_UNRESOLVED, "Second screen excluded the paper")
    if not risks:
        report(ProblemKind.NO_RISKS, "No risks have been extracted")

    authors_short = short_authors(paper.authors)
    if authors_short is None:
        report(ProblemKind.UNPARSED_AUTHORS, f"Using the full list: {paper.authors}")

    doi = normalize_doi(paper.doi)
    url = public_url(paper.url, doi)
    if doi is None and url is None:
        report(ProblemKind.NO_LINK, "Paper has neither a DOI nor a URL")

    doc_type = SCREENING_DOC_TYPES.get(paper.document_type)
    if doc_type is None:
        report(ProblemKind.UNKNOWN_DOC_TYPE, f"No mapping for {paper.document_type!r}")

    extractors = sorted(
        {risk.extraction_reviewer for risk in risks if risk.extraction_reviewer}
    )
    for name in extractors:
        if name not in staff_ids:
            report(ProblemKind.EXTRACTOR_NOT_STAFF, f"{name!r} is not in Staff")

    document = PlannedDocument(
        record_id=record_id,
        quick_ref=candidate.quick_ref,
        paper_id=paper_id,
        title=paper.title,
        authors=paper.authors,
        authors_short=authors_short or paper.authors,
        published_date=date(paper.year, 1, 1),
        doi=doi,
        url=url,
        doc_type=doc_type,
        extractor_ids=tuple(
            staff_ids[name] for name in extractors if name in staff_ids
        ),
        systematic_review=SYSTEMATIC_REVIEW,
    )
    return document, problems


def _plan_risks(
    quick_ref: str,
    *,
    paper_id: int,
    risks: Sequence[RiskRecord],
    verdicts: Mapping[str, Verdict],
    text_answers: Mapping[AnswerKey, bool],
) -> tuple[list[PlannedRisk], list[Problem]]:
    by_id = {risk.record_id: risk for risk in risks}
    problems: list[Problem] = []

    def report(risk: RiskRecord, kind: ProblemKind, detail: str) -> None:
        problems.append(
            Problem(
                paper=quick_ref,
                readable_id=risk.readable_id,
                kind=kind,
                detail=detail,
            )
        )

    for risk in risks:
        if risk.origin == REJECTED_ORIGIN:
            continue
        verdict = verdicts[risk.record_id]
        for disagreement in verdict.settled:
            report(risk, ProblemKind.SETTLED_DISAGREEMENT, _describe(disagreement))
        if verdict.not_a_risk:
            report(risk, ProblemKind.NOT_A_RISK, "Left out of the copy")

    nodes = [
        TreeNode(
            node_id=risk.record_id,
            parent_id=risk.parent_ids[0] if risk.parent_ids else None,
            order=_order(risk),
            excluded=risk.origin == REJECTED_ORIGIN
            or verdicts[risk.record_id].not_a_risk,
        )
        for risk in risks
    ]
    emptied = emptied_groups(
        nodes,
        keep={risk_id for risk_id, verdict in verdicts.items() if verdict.reviewed},
    )
    for risk in risks:
        if risk.record_id in emptied:
            report(
                risk,
                ProblemKind.EMPTIED_GROUP,
                "Left out of the copy, since all its children were",
            )
    placed = place_nodes(
        node.model_copy(update={"excluded": True}) if node.node_id in emptied else node
        for node in nodes
    )
    ev_ids = {node.node_id: ev_id(paper_id, node.path) for node in placed}
    has_children = {risk.parent_ids[0] for risk in risks if risk.parent_ids}

    planned: list[PlannedRisk] = []
    for node in placed:
        risk = by_id[node.node_id]
        verdict = verdicts[node.node_id]
        for kind, detail in _coding_problems(
            node, verdict, lost_children=node.node_id in has_children
        ):
            report(risk, kind, detail)

        if not risk.description.strip() and not risk.supporting_quote.strip():
            report(risk, ProblemKind.NO_DESCRIPTION, "No description or quote")
        evidence = parse_evidence(risk.additional_evidence)
        if evidence.unstructured:
            report(
                risk,
                ProblemKind.UNSTRUCTURED_EVIDENCE,
                "Evidence is prose, kept as a single quote with no page",
            )
        text = clean_text(
            source_readable_id=risk.readable_id,
            name=risk.name,
            description=risk.description,
            supporting_quote=risk.supporting_quote,
            page=risk.description_page,
            evidence=evidence.items,
            answers=text_answers,
        )
        for question in text.questions:
            if question.key not in text_answers:
                report(
                    risk,
                    ProblemKind.UNCHECKED_TEXT,
                    f"{question.check}: {question.text}",
                )

        planned.append(
            PlannedRisk(
                ev_id=ev_ids[node.node_id],
                parent_ev_id=ev_ids[node.parent_id] if node.parent_id else None,
                quick_ref=quick_ref,
                source_readable_id=risk.readable_id,
                name=text.name,
                description=text.description,
                description_page=risk.description_page,
                additional_evidence=(text.quote, *evidence.items)
                if text.quote
                else evidence.items,
                is_leaf=node.is_leaf,
                coding=verdict.coding if node.is_leaf else None,
                questions=text.questions,
            )
        )
    return planned, problems


def _coding_problems(
    node: PlacedNode,
    verdict: Verdict,
    *,
    lost_children: bool,
) -> list[tuple[ProblemKind, str]]:
    if not node.is_leaf:
        if not verdict.reviewed:
            return []
        return [(ProblemKind.CODED_GROUP, "A human coded this group, not a leaf")]
    problems = [
        (ProblemKind.DISAGREEMENT, _describe(disagreement))
        for disagreement in verdict.disagreements
    ]
    if verdict.missing_fields:
        detail = f"Missing {', '.join(sorted(verdict.missing_fields))}"
        if lost_children:
            detail += "; became a leaf when all its children were left out"
        problems.append((ProblemKind.UNCODED_LEAF, detail))
    return problems


def _describe(disagreement: Disagreement) -> str:
    return f"{disagreement.field}: " + ", ".join(
        f"{reviewer}={value}"
        for reviewer, value in disagreement.values_by_reviewer.items()
    )


def _order(risk: RiskRecord) -> tuple[int, ...]:
    prefix = f"{risk.quick_ref}."
    if not risk.readable_id.startswith(prefix):
        raise ValueError(f"{risk.readable_id} does not start with {prefix}")
    return tuple(
        int(component) for component in risk.readable_id.removeprefix(prefix).split(".")
    )
