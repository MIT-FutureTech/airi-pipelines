import json

import pytest

from risk_repository.merge.evidence import EvidenceItem
from risk_repository.restructure.evidence import EvidenceSource, ReconciledEvidence
from risk_repository.restructure.plan import (
    PaperRestructure,
    Problem,
    ProblemKind,
    RestructuredRisk,
)
from risk_repository.restructure.write import BlockedPlanError, restructure_updates
from toolbox.airtable import UpdateRecord

NO_EVIDENCE = ReconciledEvidence(
    items=(),
    source=EvidenceSource.NONE,
    airtable_only=(),
    sheet_only=(),
    unreadable_pages=(),
    page_conflict=False,
)


def risk(
    record_id: str,
    parent_record_id: str | None,
    evidence: ReconciledEvidence = NO_EVIDENCE,
) -> RestructuredRisk:
    return RestructuredRisk(
        record_id=record_id,
        ev_id=f"ev-{record_id}",
        parent_record_id=parent_record_id,
        parent_ev_id=f"ev-{parent_record_id}" if parent_record_id else None,
        name=f"Name {record_id}",
        is_leaf=parent_record_id is not None,
        evidence=evidence,
    )


class TestRestructureUpdates:
    def test_sets_name_parent_and_evidence(self) -> None:
        evidence = NO_EVIDENCE.model_copy(
            update={
                "items": (EvidenceItem(text="", page=3, quote="A quote."),),
                "source": EvidenceSource.SHEET,
            }
        )
        plan = PaperRestructure(
            paper="05",
            risks=(risk("recA", None), risk("recB", "recA", evidence)),
            problems=(),
        )

        updates = restructure_updates([plan])

        assert updates == [
            UpdateRecord(
                id="recA",
                fields={"Name": "Name recA", "Parent": [], "Additional evidence": ""},
            ),
            UpdateRecord(
                id="recB",
                fields={
                    "Name": "Name recB",
                    "Parent": ["recA"],
                    "Additional evidence": json.dumps(
                        [{"text": "", "page": 3, "quote": "A quote."}],
                        separators=(",", ":"),
                    ),
                },
            ),
        ]

    def test_refuses_while_any_paper_is_blocked(self) -> None:
        ready = PaperRestructure(paper="05", risks=(risk("recA", None),), problems=())
        blocked = PaperRestructure(
            paper="06",
            risks=(risk("recB", None),),
            problems=(
                Problem(
                    paper="06",
                    ev_id="06.01.00",
                    kind=ProblemKind.DUPLICATE_EV_ID,
                    detail="2 rows share it",
                ),
            ),
        )

        with pytest.raises(BlockedPlanError, match="06"):
            restructure_updates([ready, blocked])
