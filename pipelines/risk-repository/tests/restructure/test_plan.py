import json
from collections.abc import Sequence

from risk_repository.merge.evidence import EvidenceItem
from risk_repository.restructure.evidence import EvidenceSource
from risk_repository.restructure.plan import (
    PaperRestructure,
    Problem,
    ProblemKind,
    plan_restructure,
)
from risk_repository.restructure.sheet import PublishedEvidence
from risk_repository.restructure.sources import ProductionRisk

CATEGORY = "Risk Category"
SUBCATEGORY = "Risk Sub-Category"


def row(
    ev_id: str,
    level: str,
    *,
    category: str = "A category",
    subcategory: str = "",
    evidence: Sequence[str] = (),
    page: int | None = None,
    record_id: str | None = None,
) -> ProductionRisk:
    return ProductionRisk(
        record_id=record_id or f"rec{ev_id}",
        ev_id=ev_id,
        category_level=level,
        risk_category=category,
        risk_subcategory=subcategory,
        additional_evidence=json.dumps(list(evidence)) if evidence else None,
        evidence_page=page,
    )


def plan_one(
    rows: Sequence[ProductionRisk],
    published: dict[str, tuple[PublishedEvidence, ...]] | None = None,
) -> PaperRestructure:
    [plan], _ = plan_restructure(rows, published or {})
    return plan


def kinds(problems: Sequence[Problem]) -> list[tuple[str, ProblemKind]]:
    return [(problem.ev_id, problem.kind) for problem in problems]


class TestPlanRestructure:
    def test_derives_parents_names_and_leaves(self) -> None:
        plan = plan_one(
            [
                row("05.01.01", SUBCATEGORY, subcategory="Child"),
                row("05.01.00", CATEGORY, category="Group "),
                row("05.02.00", CATEGORY, category="Lone"),
            ]
        )

        assert [
            (r.ev_id, r.parent_ev_id, r.parent_record_id, r.name, r.is_leaf)
            for r in plan.risks
        ] == [
            ("05.01.00", None, None, "Group", False),
            ("05.01.01", "05.01.00", "rec05.01.00", "Child", True),
            ("05.02.00", None, None, "Lone", True),
        ]
        assert plan.problems == ()

    def test_rows_of_a_group_without_its_00_row_are_roots(self) -> None:
        plan = plan_one([row("05.01.01", SUBCATEGORY, subcategory="Child")])

        assert plan.risks[0].parent_ev_id is None
        assert not plan.is_blocked

    def test_names_ignore_the_other_levels_label(self) -> None:
        plan = plan_one([row("05.01.00", CATEGORY, category="Group", subcategory="-")])

        assert plan.risks[0].name == "Group"

    def test_blocks_a_placeholder_name(self) -> None:
        plan = plan_one([row("05.01.01", SUBCATEGORY, subcategory=" - ")])

        assert kinds(plan.problems) == [("05.01.01", ProblemKind.NO_NAME)]
        assert plan.is_blocked

    def test_blocks_duplicate_ev_ids_and_leaves_their_children_unparented(
        self,
    ) -> None:
        plan = plan_one(
            [
                row("05.01.00", CATEGORY, record_id="recA"),
                row("05.01.00", CATEGORY, record_id="recB"),
                row("05.01.01", SUBCATEGORY, subcategory="Child"),
            ]
        )

        assert kinds(plan.problems) == [
            ("05.01.00", ProblemKind.DUPLICATE_EV_ID),
            ("05.01.00", ProblemKind.DUPLICATE_EV_ID),
        ]
        assert plan.risks[2].parent_ev_id is None

    def test_blocks_a_malformed_ev_id(self) -> None:
        plan = plan_one([row("05.01.01.a", SUBCATEGORY, subcategory="Odd")])

        assert kinds(plan.problems) == [("05.01.01.a", ProblemKind.MALFORMED_EV_ID)]

    def test_warns_about_a_level_that_disagrees_with_the_ev_id(self) -> None:
        plan = plan_one(
            [
                row("05.01.00", SUBCATEGORY, subcategory="Sub"),
                row("05.02.03", CATEGORY, category="Cat"),
            ]
        )

        assert kinds(plan.problems) == [
            ("05.01.00", ProblemKind.LEVEL_MISMATCH),
            ("05.02.03", ProblemKind.LEVEL_MISMATCH),
        ]
        assert [risk.name for risk in plan.risks] == ["Sub", "Cat"]
        assert not plan.is_blocked

    def test_a_00_row_below_category_level_is_not_a_parent(self) -> None:
        plan = plan_one(
            [
                row("05.01.00", SUBCATEGORY, subcategory="First"),
                row("05.01.01", SUBCATEGORY, subcategory="Second"),
            ]
        )

        assert [(r.ev_id, r.parent_ev_id, r.is_leaf) for r in plan.risks] == [
            ("05.01.00", None, True),
            ("05.01.01", None, True),
        ]

    def test_groups_rows_by_paper(self) -> None:
        plans, _ = plan_restructure(
            [row("06.01.00", CATEGORY), row("05.01.00", CATEGORY)], {}
        )

        assert [plan.paper for plan in plans] == ["05", "06"]

    def test_takes_published_evidence_and_reports_disagreements(self) -> None:
        plan = plan_one(
            [
                row("05.01.00", CATEGORY, evidence=["One. Two."], page=4),
                row("05.02.00", CATEGORY, evidence=["Mine."]),
            ],
            {
                "05.01.00": (
                    PublishedEvidence(quote="One.", page="3"),
                    PublishedEvidence(quote="Two.", page="5"),
                ),
                "05.02.00": (PublishedEvidence(quote="Theirs.", page=""),),
            },
        )

        first, second = plan.risks
        assert first.evidence.source == EvidenceSource.SHEET
        assert first.evidence.items == (
            EvidenceItem(text="", page=3, quote="One."),
            EvidenceItem(text="", page=5, quote="Two."),
        )
        assert second.evidence.source == EvidenceSource.AIRTABLE
        assert kinds(plan.problems) == [
            ("05.01.00", ProblemKind.PAGE_CONFLICT),
            ("05.02.00", ProblemKind.EVIDENCE_DIFFERS),
        ]
        assert not plan.is_blocked

    def test_reports_published_evidence_for_a_missing_risk(self) -> None:
        _, problems = plan_restructure(
            [row("05.01.00", CATEGORY)],
            {"05.01.09": (PublishedEvidence(quote="Stray.", page="1"),)},
        )

        assert kinds(problems) == [("05.01.09", ProblemKind.UNMATCHED_SHEET_EVIDENCE)]
