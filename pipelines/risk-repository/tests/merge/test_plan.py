from collections.abc import Sequence
from datetime import date

import pytest

from risk_repository.classify import Entity, Intent, Subdomain, Timing
from risk_repository.classify_pending.reviews import ReviewField
from risk_repository.classify_pending.risks import REJECTED_ORIGIN
from risk_repository.merge.codings import NOT_A_RISK, Coding, Review, ReviewMode
from risk_repository.merge.documents import DocType
from risk_repository.merge.evidence import EvidenceItem
from risk_repository.merge.plan import (
    CandidatePaper,
    PaperPlan,
    Problem,
    ProblemKind,
    candidate_papers,
    plan_merge,
)
from risk_repository.merge.sources import (
    ExtractionRecord,
    ProductionDocument,
    RiskRecord,
    ScreenedPaper,
    StaffMember,
)
from risk_repository.merge.text import AnswerKey, TextCheck, TextQuestion

APPROVED = "model-added, human-approved"
DESCRIPTION = "A description long enough that nobody need ask whether it is a sentence."
QUOTE = (
    "A supporting quote from the paper, long enough and different enough from the "
    "description to add to it."
)
QUICK_REF = "Doe2025"
CODING = Coding(
    entity=Entity.AI,
    intent=Intent.UNINTENTIONAL,
    timing=Timing.POST_DEPLOYMENT,
    subdomain=Subdomain.LACK_OF_ROBUSTNESS,
)
PRODUCTION = [
    ProductionDocument(
        record_id="recDoc1", quick_ref="Old2020", paper_id=1, title="Old paper"
    ),
    ProductionDocument(
        record_id="recDoc2", quick_ref="Old2021", paper_id=2, title="Older paper"
    ),
]
STAFF = [StaffMember(record_id="recStaff", name="Ada Lovelace")]


def screened(**changes: object) -> ScreenedPaper:
    fields: dict[str, object] = {
        "record_id": "recScreen",
        "title": "A Paper",
        "authors": "Doe J.; Roe R.",
        "year": 2025,
        "doi": "arXiv:2501.00001",
        "url": "http://arxiv.org/abs/2501.00001",
        "document_type": "Review",
    }
    return ScreenedPaper.model_validate(fields | changes)


def candidate(quick_ref: str = QUICK_REF, **changes: object) -> CandidatePaper:
    return CandidatePaper(quick_ref=quick_ref, screening=screened(**changes))


def risk(
    readable_suffix: str,
    *,
    parent: str | None = None,
    quick_ref: str = QUICK_REF,
    origin: str = APPROVED,
    name: str | None = None,
    description: str = DESCRIPTION,
    supporting_quote: str = "A quote.",
    evidence: str | None = None,
) -> RiskRecord:
    readable_id = f"{quick_ref}.{readable_suffix}"
    return RiskRecord.model_validate(
        {
            "record_id": f"rec{readable_id}",
            "ReadableId": readable_id,
            "QuickRef": quick_ref,
            "Name": name or f"Risk {readable_suffix}",
            "Parent": [f"rec{quick_ref}.{parent}"] if parent else [],
            "Description": description,
            "DescriptionPage": 4,
            "SupportingQuote": supporting_quote,
            "AdditionalEvidence": evidence,
            "Reviewer": "Ada",
            "Origin": origin,
        }
    )


def coded(
    risk_record: RiskRecord,
    reviewer: str = "Ada",
    coding: Coding = CODING,
) -> list[Review]:
    values = {
        ReviewField.ENTITY: coding.entity,
        ReviewField.INTENT: coding.intent,
        ReviewField.TIMING: coding.timing,
        ReviewField.SUBDOMAIN: coding.subdomain,
    }
    return [
        Review(
            risk_id=risk_record.record_id,
            reviewer=reviewer,
            field=field,
            value=value,
            mode=ReviewMode.ANCHORED,
        )
        for field, value in values.items()
    ]


def dismissed(risk_record: RiskRecord) -> Review:
    return Review(
        risk_id=risk_record.record_id,
        reviewer="Ada",
        field=ReviewField.VALIDITY,
        value=NOT_A_RISK,
        mode=ReviewMode.ANCHORED,
    )


def plan_one(
    risks: Sequence[RiskRecord],
    reviews: Sequence[Review] = (),
    *,
    paper: CandidatePaper | None = None,
    text_answers: dict[AnswerKey, bool] | None = None,
    deciding_reviewer: str | None = None,
) -> PaperPlan:
    [plan] = plan_merge(
        [paper or candidate()],
        risks=risks,
        reviews=reviews,
        production_documents=PRODUCTION,
        staff=STAFF,
        staff_aliases={"Ada": "Ada Lovelace"},
        deciding_reviewer=deciding_reviewer,
        text_answers=text_answers or {},
    )
    return plan


def kinds(problems: Sequence[Problem]) -> list[tuple[str | None, ProblemKind]]:
    return [(problem.readable_id, problem.kind) for problem in problems]


class TestCandidatePapers:
    def test_pairs_papers_with_quick_refs_in_quick_ref_order(self) -> None:
        candidates, problems = candidate_papers(
            [screened(record_id="recB"), screened(record_id="recA")],
            [
                ExtractionRecord(quick_ref="Zed2025", screening_ids=["recA"]),
                ExtractionRecord(quick_ref="Abe2025", screening_ids=["recB"]),
            ],
        )

        assert [(c.quick_ref, c.screening.record_id) for c in candidates] == [
            ("Abe2025", "recB"),
            ("Zed2025", "recA"),
        ]
        assert problems == []

    def test_reports_a_paper_without_an_extraction(self) -> None:
        candidates, problems = candidate_papers([screened(title="Lost")], [])

        assert candidates == []
        assert kinds(problems) == [(None, ProblemKind.NO_QUICK_REF)]
        assert problems[0].paper == "Lost"


class TestPlanDocuments:
    def test_numbers_papers_after_production(self) -> None:
        plans = plan_merge(
            [candidate("Abe2025"), candidate("Zed2025")],
            risks=[risk("01", quick_ref="Abe2025"), risk("01", quick_ref="Zed2025")],
            reviews=[],
            production_documents=PRODUCTION,
            staff=STAFF,
            staff_aliases={"Ada": "Ada Lovelace"},
            deciding_reviewer=None,
            text_answers={},
        )

        assert [plan.document.paper_id for plan in plans] == [3, 4]

    def test_numbers_ready_papers_before_blocked_ones(self) -> None:
        ready = risk("01", quick_ref="Zed2025")

        plans = plan_merge(
            [candidate("Abe2025"), candidate("Zed2025")],
            risks=[ready],
            reviews=coded(ready),
            production_documents=PRODUCTION,
            staff=STAFF,
            staff_aliases={"Ada": "Ada Lovelace"},
            deciding_reviewer=None,
            text_answers={},
        )

        assert [
            (plan.document.quick_ref, plan.document.paper_id, plan.is_blocked)
            for plan in plans
        ] == [("Zed2025", 3, False), ("Abe2025", 4, True)]
        assert plans[0].risks[0].ev_id == "03.01.00"

    def test_converts_bibliographic_details(self) -> None:
        document = plan_one([risk("01")]).document

        assert document.authors_short == "Doe & Roe"
        assert document.published_date == date(2025, 1, 1)
        assert document.doi == "10.48550/arXiv.2501.00001"
        assert document.url == "http://arxiv.org/abs/2501.00001"
        assert document.doc_type == DocType.JOURNAL_ARTICLE
        assert document.extractor_ids == ("recStaff",)

    def test_blocks_a_quick_ref_already_in_production(self) -> None:
        plan = plan_one([risk("01", quick_ref="Old2020")], paper=candidate("Old2020"))

        assert plan.is_blocked
        assert (None, ProblemKind.QUICK_REF_TAKEN) in kinds(plan.problems)

    def test_recognises_a_paper_an_earlier_run_copied(self) -> None:
        copied = ProductionDocument(
            record_id="recCopied", quick_ref="Abe2025", paper_id=3, title="A Paper"
        )

        plans = plan_merge(
            [candidate("Abe2025"), candidate("Zed2025")],
            risks=[risk("01", quick_ref="Abe2025"), risk("01", quick_ref="Zed2025")],
            reviews=[],
            production_documents=[*PRODUCTION, copied],
            staff=STAFF,
            staff_aliases={"Ada": "Ada Lovelace"},
            deciding_reviewer=None,
            text_answers={},
        )

        assert [(p.document.record_id, p.document.paper_id) for p in plans] == [
            ("recCopied", 3),
            (None, 4),
        ]
        assert ProblemKind.QUICK_REF_TAKEN not in {
            problem.kind for plan in plans for problem in plan.problems
        }

    def test_blocks_an_extractor_missing_from_staff(self) -> None:
        [plan] = plan_merge(
            [candidate()],
            risks=[risk("01")],
            reviews=coded(risk("01")),
            production_documents=PRODUCTION,
            staff=STAFF,
            staff_aliases={},
            deciding_reviewer=None,
            text_answers={},
        )

        assert plan.is_blocked
        assert kinds(plan.problems) == [(None, ProblemKind.EXTRACTOR_NOT_STAFF)]

    def test_rejects_an_alias_for_someone_not_in_staff(self) -> None:
        with pytest.raises(ValueError, match="Grace Hopper"):
            plan_merge(
                [candidate()],
                risks=[],
                reviews=[],
                production_documents=PRODUCTION,
                staff=STAFF,
                staff_aliases={"Grace": "Grace Hopper"},
                deciding_reviewer=None,
                text_answers={},
            )

    def test_blocks_a_paper_without_risks(self) -> None:
        plan = plan_one([])

        assert plan.is_blocked
        assert kinds(plan.problems) == [(None, ProblemKind.NO_RISKS)]

    @pytest.mark.parametrize(
        "screening",
        [{"review_status_1": "needs_discussion"}, {"human_include_2": "Exclude"}],
    )
    def test_blocks_an_unresolved_screen(self, screening: dict[str, str]) -> None:
        one = risk("01")

        plan = plan_one([one], coded(one), paper=candidate(**screening))

        assert kinds(plan.problems) == [(None, ProblemKind.SCREENING_UNRESOLVED)]

    def test_warns_about_authors_it_cannot_abbreviate(self) -> None:
        one = risk("01")

        plan = plan_one([one], coded(one), paper=candidate(authors="ACME Institute"))

        assert not plan.is_blocked
        assert plan.document.authors_short == "ACME Institute"
        assert kinds(plan.problems) == [(None, ProblemKind.UNPARSED_AUTHORS)]


class TestPlanRisks:
    def test_builds_the_tree(self) -> None:
        group, leaf = risk("01"), risk("01.01", parent="01")

        plan = plan_one([leaf, group], coded(leaf))

        assert [
            (r.ev_id, r.parent_ev_id, r.source_readable_id, r.is_leaf, r.coding)
            for r in plan.risks
        ] == [
            ("03.01.00", None, "Doe2025.01", False, None),
            ("03.01.01", "03.01.00", "Doe2025.01.01", True, CODING),
        ]
        assert plan.problems == ()

    def test_leaves_out_rejected_risks_and_closes_gaps(self) -> None:
        first, rejected, last = (
            risk("01"),
            risk("02", origin=REJECTED_ORIGIN),
            risk("03"),
        )

        plan = plan_one([first, rejected, last], [*coded(first), *coded(last)])

        assert [(r.ev_id, r.source_readable_id) for r in plan.risks] == [
            ("03.01.00", "Doe2025.01"),
            ("03.02.00", "Doe2025.03"),
        ]

    def test_leaves_out_a_risk_dismissed_as_not_a_risk(self) -> None:
        kept, dismissed_risk = risk("01"), risk("02")

        plan = plan_one(
            [kept, dismissed_risk], [*coded(kept), dismissed(dismissed_risk)]
        )

        assert [r.source_readable_id for r in plan.risks] == ["Doe2025.01"]
        assert kinds(plan.problems) == [("Doe2025.02", ProblemKind.NOT_A_RISK)]
        assert not plan.is_blocked

    def test_leaves_out_a_group_whose_children_were_all_left_out(self) -> None:
        group, only_child = risk("01"), risk("01.01", parent="01")
        other = risk("02")

        plan = plan_one(
            [group, only_child, other], [dismissed(only_child), *coded(other)]
        )

        assert [(r.ev_id, r.source_readable_id) for r in plan.risks] == [
            ("03.01.00", "Doe2025.02")
        ]
        assert kinds(plan.problems) == [
            ("Doe2025.01.01", ProblemKind.NOT_A_RISK),
            ("Doe2025.01", ProblemKind.EMPTIED_GROUP),
        ]
        assert not plan.is_blocked

    def test_keeps_a_coded_group_whose_children_were_all_left_out(self) -> None:
        group, only_child = risk("01"), risk("01.01", parent="01")

        plan = plan_one([group, only_child], [*coded(group), dismissed(only_child)])

        assert [(r.source_readable_id, r.is_leaf, r.coding) for r in plan.risks] == [
            ("Doe2025.01", True, CODING)
        ]
        assert not plan.is_blocked

    def test_blocks_a_kept_group_coded_only_in_part(self) -> None:
        group, only_child = risk("01"), risk("01.01", parent="01")

        plan = plan_one([group, only_child], [coded(group)[0], dismissed(only_child)])

        assert kinds(plan.problems) == [
            ("Doe2025.01.01", ProblemKind.NOT_A_RISK),
            ("Doe2025.01", ProblemKind.UNCODED_LEAF),
        ]
        assert "children were left out" in plan.problems[1].detail

    def test_blocks_an_uncoded_leaf(self) -> None:
        plan = plan_one([risk("01")])

        assert plan.is_blocked
        assert kinds(plan.problems) == [("Doe2025.01", ProblemKind.UNCODED_LEAF)]

    def test_blocks_a_coded_group(self) -> None:
        group, leaf = risk("01"), risk("01.01", parent="01")

        plan = plan_one([group, leaf], [*coded(group), *coded(leaf)])

        assert kinds(plan.problems) == [("Doe2025.01", ProblemKind.CODED_GROUP)]
        assert plan.risks[0].coding is None

    def test_blocks_a_disagreement(self) -> None:
        one = risk("01")
        other = CODING.model_copy(update={"entity": Entity.HUMAN})

        plan = plan_one([one], [*coded(one, "Ada"), *coded(one, "Grace", other)])

        assert kinds(plan.problems) == [("Doe2025.01", ProblemKind.DISAGREEMENT)]
        assert plan.problems[0].detail == "entity: Ada=ai, Grace=human"

    def test_lets_the_deciding_reviewer_settle_a_disagreement(self) -> None:
        one = risk("01")
        other = CODING.model_copy(update={"entity": Entity.HUMAN})

        plan = plan_one(
            [one],
            [*coded(one, "Ada"), *coded(one, "Grace", other)],
            deciding_reviewer="Grace",
        )

        assert not plan.is_blocked
        assert plan.risks[0].coding == other
        assert kinds(plan.problems) == [
            ("Doe2025.01", ProblemKind.SETTLED_DISAGREEMENT)
        ]
        assert plan.problems[0].detail == "entity: Ada=ai, Grace=human"

    def test_lists_a_dismissal_the_deciding_reviewer_settled(self) -> None:
        kept, contested = risk("01"), risk("02")

        plan = plan_one(
            [kept, contested],
            [*coded(kept), dismissed(contested), *coded(contested, "Grace")],
            deciding_reviewer="Ada",
        )

        assert [r.source_readable_id for r in plan.risks] == ["Doe2025.01"]
        assert kinds(plan.problems) == [
            ("Doe2025.02", ProblemKind.SETTLED_DISAGREEMENT),
            ("Doe2025.02", ProblemKind.NOT_A_RISK),
        ]

    def test_falls_back_to_the_supporting_quote(self) -> None:
        one = risk("01", description=" ", supporting_quote=QUOTE)

        plan = plan_one([one], coded(one))

        assert plan.risks[0].description == QUOTE

    def test_strips_heading_codes(self) -> None:
        one = risk("01", name="4.2 Risk", description=f"4.2 {DESCRIPTION}")

        plan = plan_one([one], coded(one))

        assert (plan.risks[0].name, plan.risks[0].description) == ("Risk", DESCRIPTION)

    def test_empties_a_description_that_repeats_the_name(self) -> None:
        one = risk("01", description="Risk 01", supporting_quote="1. Risk 01")

        plan = plan_one([one], coded(one))

        assert plan.risks[0].description == ""
        assert plan.problems == ()

    def test_adds_a_quote_that_says_more_as_first_evidence(self) -> None:
        one = risk(
            "01",
            supporting_quote=QUOTE,
            evidence='[{"text": "", "page": 9, "quote": "Later evidence."}]',
        )

        plan = plan_one([one], coded(one))

        assert plan.risks[0].additional_evidence == (
            EvidenceItem(text="", page=4, quote=QUOTE),
            EvidenceItem(text="", page=9, quote="Later evidence."),
        )

    def test_warns_about_a_question_nobody_answered(self) -> None:
        one = risk("01", description="Models obey hidden text.")

        plan = plan_one([one], coded(one))

        assert plan.risks[0].description == "Models obey hidden text"
        assert plan.risks[0].questions == (
            TextQuestion(
                source_readable_id="Doe2025.01",
                check=TextCheck.FULL_SENTENCE,
                text="Models obey hidden text.",
            ),
        )
        assert kinds(plan.problems) == [("Doe2025.01", ProblemKind.UNCHECKED_TEXT)]

    def test_uses_an_answer(self) -> None:
        one = risk("01", description="Models obey hidden text.")
        sentence = TextQuestion(
            source_readable_id="Doe2025.01",
            check=TextCheck.FULL_SENTENCE,
            text="Models obey hidden text.",
        )

        plan = plan_one([one], coded(one), text_answers={sentence.key: True})

        assert plan.risks[0].description == "Models obey hidden text."
        assert plan.problems == ()

    def test_warns_about_a_risk_with_no_description(self) -> None:
        one = risk("01", description="", supporting_quote="")

        plan = plan_one([one], coded(one))

        assert not plan.is_blocked
        assert kinds(plan.problems) == [("Doe2025.01", ProblemKind.NO_DESCRIPTION)]

    def test_keeps_prose_evidence_with_a_warning(self) -> None:
        one = risk("01", evidence="Some prose.")

        plan = plan_one([one], coded(one))

        assert plan.risks[0].additional_evidence == (
            EvidenceItem(text="", page=None, quote="Some prose."),
        )
        assert kinds(plan.problems) == [
            ("Doe2025.01", ProblemKind.UNSTRUCTURED_EVIDENCE)
        ]
