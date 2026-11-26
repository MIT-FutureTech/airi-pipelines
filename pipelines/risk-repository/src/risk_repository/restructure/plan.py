import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from enum import StrEnum

from pydantic import BaseModel

from risk_repository.merge.plan import Severity
from risk_repository.restructure.evidence import (
    EvidenceSource,
    ReconciledEvidence,
    parse_legacy_evidence,
    reconcile_evidence,
)
from risk_repository.restructure.sheet import PublishedEvidence
from risk_repository.restructure.sources import ProductionRisk

EV_ID = re.compile(r"(?P<paper>\d{2,})\.(?P<category>\d{2})\.(?P<subcategory>\d{2})")
GROUP_SUBCATEGORY = "00"
RISK_CATEGORY_LEVEL = "Risk Category"
NAME_PLACEHOLDERS = frozenset({"-"})


class ProblemKind(StrEnum):
    MALFORMED_EV_ID = "malformed Ev_ID"
    DUPLICATE_EV_ID = "duplicate Ev_ID"
    LEVEL_MISMATCH = "level disagrees with Ev_ID"
    NO_NAME = "no name"
    EVIDENCE_DIFFERS = "evidence differs from Sheet"
    PAGE_CONFLICT = "page differs from Sheet"
    UNREADABLE_PAGE = "unreadable Sheet page"
    UNMATCHED_SHEET_EVIDENCE = "Sheet evidence without a risk"


SEVERITIES = {
    ProblemKind.MALFORMED_EV_ID: Severity.BLOCKING,
    ProblemKind.DUPLICATE_EV_ID: Severity.BLOCKING,
    ProblemKind.LEVEL_MISMATCH: Severity.WARNING,
    ProblemKind.NO_NAME: Severity.BLOCKING,
    ProblemKind.EVIDENCE_DIFFERS: Severity.WARNING,
    ProblemKind.PAGE_CONFLICT: Severity.WARNING,
    ProblemKind.UNREADABLE_PAGE: Severity.WARNING,
    ProblemKind.UNMATCHED_SHEET_EVIDENCE: Severity.WARNING,
}


class Problem(BaseModel, frozen=True):
    """Something about an existing row that needs a person's attention.

    A blocking problem stops the row's paper from being restructured.
    """

    paper: str
    ev_id: str
    kind: ProblemKind
    detail: str

    @property
    def severity(self) -> Severity:
        return SEVERITIES[self.kind]


class RestructuredRisk(BaseModel, frozen=True):
    """An existing row with the fields the tree model adds or rewrites."""

    record_id: str
    ev_id: str
    parent_record_id: str | None
    parent_ev_id: str | None
    name: str
    is_leaf: bool
    evidence: ReconciledEvidence


class PaperRestructure(BaseModel, frozen=True):
    paper: str
    risks: tuple[RestructuredRisk, ...]
    problems: tuple[Problem, ...]

    @property
    def is_blocked(self) -> bool:
        return any(problem.severity == Severity.BLOCKING for problem in self.problems)


def plan_restructure(
    risks: Iterable[ProductionRisk],
    published: Mapping[str, Sequence[PublishedEvidence]],
) -> tuple[list[PaperRestructure], list[Problem]]:
    """Plan the tree fields for production's existing rows, paper by paper.

    A row's parent is its group's `.00` row, found by Ev_ID, provided that row's level
    is Risk Category; otherwise the group's rows are roots. A row's name is its category label if its level is
    Risk Category, and its subcategory label otherwise.

    Also returns problems with the Sheet's evidence that belong to no row.
    """
    by_paper: dict[str, list[ProductionRisk]] = defaultdict(list)
    for risk in risks:
        by_paper[risk.ev_id.split(".")[0]].append(risk)

    plans = [
        _plan_paper(paper, sorted(rows, key=lambda row: row.ev_id), published)
        for paper, rows in sorted(by_paper.items())
    ]

    known = {risk.ev_id for plan in plans for risk in plan.risks}
    unmatched = [
        Problem(
            paper=ev_id.split(".")[0],
            ev_id=ev_id,
            kind=ProblemKind.UNMATCHED_SHEET_EVIDENCE,
            detail=f"{len(items)} published items for a risk Airtable lacks",
        )
        for ev_id, items in sorted(published.items())
        if ev_id not in known
    ]
    return plans, unmatched


def _plan_paper(
    paper: str,
    rows: Sequence[ProductionRisk],
    published: Mapping[str, Sequence[PublishedEvidence]],
) -> PaperRestructure:
    problems: list[Problem] = []

    def report(row: ProductionRisk, kind: ProblemKind, detail: str) -> None:
        problems.append(Problem(paper=paper, ev_id=row.ev_id, kind=kind, detail=detail))

    counts = Counter(row.ev_id for row in rows)
    unique = {row.ev_id: row for row in rows if counts[row.ev_id] == 1}

    parents: dict[str, ProductionRisk | None] = {}
    for row in rows:
        parents[row.record_id] = None
        match = EV_ID.fullmatch(row.ev_id)
        if counts[row.ev_id] > 1:
            report(
                row, ProblemKind.DUPLICATE_EV_ID, f"{counts[row.ev_id]} rows share it"
            )
        if match is None:
            report(row, ProblemKind.MALFORMED_EV_ID, "Not of the form PP.CC.SS")
            continue
        is_group_row = match["subcategory"] == GROUP_SUBCATEGORY
        if is_group_row != (row.category_level == RISK_CATEGORY_LEVEL):
            report(
                row,
                ProblemKind.LEVEL_MISMATCH,
                f"Category level is {row.category_level!r}",
            )
        if not is_group_row:
            group = unique.get(
                f"{match['paper']}.{match['category']}.{GROUP_SUBCATEGORY}"
            )
            if group is not None and group.category_level == RISK_CATEGORY_LEVEL:
                parents[row.record_id] = group

    has_children = {
        parent.record_id for parent in parents.values() if parent is not None
    }
    restructured: list[RestructuredRisk] = []
    for row in rows:
        name = _name(row)
        if not name:
            report(row, ProblemKind.NO_NAME, "Its level's label is empty")
        evidence = reconcile_evidence(
            parse_legacy_evidence(row.additional_evidence),
            row.evidence_page,
            published.get(row.ev_id, ()),
        )
        for kind, detail in _evidence_problems(evidence, row.evidence_page):
            report(row, kind, detail)
        parent = parents[row.record_id]
        restructured.append(
            RestructuredRisk(
                record_id=row.record_id,
                ev_id=row.ev_id,
                parent_record_id=parent.record_id if parent else None,
                parent_ev_id=parent.ev_id if parent else None,
                name=name,
                is_leaf=row.record_id not in has_children,
                evidence=evidence,
            )
        )
    return PaperRestructure(
        paper=paper,
        risks=tuple(restructured),
        problems=tuple(problems),
    )


def _name(row: ProductionRisk) -> str:
    label = (
        row.risk_category
        if row.category_level == RISK_CATEGORY_LEVEL
        else row.risk_subcategory
    ).strip()
    return "" if label in NAME_PLACEHOLDERS else label


def _evidence_problems(
    evidence: ReconciledEvidence,
    airtable_page: int | None,
) -> list[tuple[ProblemKind, str]]:
    problems: list[tuple[ProblemKind, str]] = []
    if evidence.source == EvidenceSource.AIRTABLE:
        problems.append(
            (
                ProblemKind.EVIDENCE_DIFFERS,
                (
                    f"{len(evidence.airtable_only)} quotes only in Airtable, "
                    f"{len(evidence.sheet_only)} only in the Sheet"
                ),
            )
        )
    if evidence.page_conflict:
        sheet_pages = sorted({item.page for item in evidence.items if item.page})
        problems.append(
            (
                ProblemKind.PAGE_CONFLICT,
                f"Airtable has page {airtable_page}, the Sheet {sheet_pages}",
            )
        )
    problems.extend(
        (ProblemKind.UNREADABLE_PAGE, f"Sheet page {page!r} is not a number")
        for page in evidence.unreadable_pages
    )
    return problems
