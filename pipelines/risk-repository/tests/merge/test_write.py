from datetime import date

import pytest

from risk_repository.classify import Entity, Intent, Subdomain, Timing
from risk_repository.merge.codings import Coding
from risk_repository.merge.documents import DocType
from risk_repository.merge.evidence import EvidenceItem
from risk_repository.merge.plan import (
    PaperPlan,
    PlannedDocument,
    PlannedRisk,
    Problem,
    ProblemKind,
)
from risk_repository.merge.snapshot import Snapshot, SnapshotRecord
from risk_repository.merge.taxonomy import Taxonomy
from risk_repository.merge.write import (
    WRITTEN_DOCUMENT_FIELDS,
    WRITTEN_RISK_FIELDS,
    MergedRowsChangedError,
    check_ready,
    check_unchanged,
    document_fields,
    parent_updates,
    risk_fields,
    risk_writes,
)
from risk_repository.restructure.write import BlockedPlanError
from toolbox.airtable import JsonValue, UpdateRecord

CODING = Coding(
    entity=Entity.AI,
    intent=Intent.OTHER,
    timing=Timing.POST_DEPLOYMENT,
    subdomain=Subdomain.LACK_OF_ROBUSTNESS,
)
TAXONOMY = Taxonomy(
    causal={
        ("Entity", "ai"): "recAI",
        ("Intent", "other"): "recIntentOther",
        ("Timing", "post-deployment"): "recPost",
    },
    domains={"7": "rec7", "7.3": "rec7.3"},
)
DOCUMENT = PlannedDocument(
    record_id=None,
    quick_ref="Doe2025",
    paper_id=75,
    title="A Paper",
    authors="Doe J.; Roe R.",
    authors_short="Doe & Roe",
    published_date=date(2025, 1, 1),
    doi="10.1/x",
    url=None,
    doc_type=DocType.JOURNAL_ARTICLE,
    extractor_ids=("recStaff",),
    systematic_review="Yes",
)
GROUP = PlannedRisk(
    ev_id="75.01.00",
    parent_ev_id=None,
    quick_ref="Doe2025",
    source_readable_id="Doe2025.01",
    name="Group",
    description="A group.",
    description_page=2,
    additional_evidence=(),
    is_leaf=False,
    coding=None,
    questions=(),
)
LEAF = PlannedRisk(
    ev_id="75.01.01",
    parent_ev_id="75.01.00",
    quick_ref="Doe2025",
    source_readable_id="Doe2025.01.01",
    name="Leaf",
    description="A leaf.",
    description_page=None,
    additional_evidence=(EvidenceItem(text="", page=3, quote="A quote."),),
    is_leaf=True,
    coding=CODING,
    questions=(),
)
PLAN = PaperPlan(document=DOCUMENT, risks=(GROUP, LEAF), problems=())


class TestCheckReady:
    def test_accepts_ready_papers(self) -> None:
        check_ready([PLAN], [])

    def test_refuses_a_blocked_paper(self) -> None:
        blocked = PLAN.model_copy(
            update={
                "problems": (
                    Problem(
                        paper="Doe2025",
                        readable_id=None,
                        kind=ProblemKind.NO_RISKS,
                        detail="",
                    ),
                )
            }
        )

        with pytest.raises(BlockedPlanError, match="Doe2025"):
            check_ready([PLAN, blocked], [])

    def test_refuses_a_blocking_problem_outside_any_paper(self) -> None:
        orphan = Problem(
            paper="A Paper Without A QuickRef",
            readable_id=None,
            kind=ProblemKind.NO_QUICK_REF,
            detail="",
        )

        with pytest.raises(BlockedPlanError, match="Without A QuickRef"):
            check_ready([PLAN], [orphan])


MERGED = Snapshot(
    documents=(SnapshotRecord(id="recDoc", fields={"QuickRef": "Doe2025"}),),
    risks=(
        SnapshotRecord(
            id="recLeaf",
            fields={"Source_ReadableId": "Doe2025.01.01", "Name": "Leaf", "Live": 0},
        ),
    ),
)


def edited(**fields: JsonValue) -> Snapshot:
    [risk] = MERGED.risks
    return MERGED.model_copy(
        update={
            "risks": (risk.model_copy(update={"fields": {**risk.fields, **fields}}),)
        }
    )


class TestWrittenFields:
    def test_match_the_document_writer(self) -> None:
        assert document_fields(DOCUMENT).keys() == WRITTEN_DOCUMENT_FIELDS

    def test_match_the_risk_writer_and_the_parent(self) -> None:
        fields = risk_fields(LEAF, document_record_id="recDoc", taxonomy=TAXONOMY)

        assert fields.keys() | {"Parent"} == WRITTEN_RISK_FIELDS


class TestCheckUnchanged:
    def test_accepts_a_first_write(self) -> None:
        check_unchanged(None, Snapshot(documents=(), risks=()))

    def test_refuses_merged_rows_without_a_snapshot(self) -> None:
        with pytest.raises(MergedRowsChangedError, match="1 merged risks"):
            check_unchanged(None, MERGED)

    def test_accepts_unchanged_rows(self) -> None:
        check_unchanged(MERGED, MERGED)

    def test_ignores_fields_the_merge_does_not_write(self) -> None:
        check_unchanged(MERGED, edited(Live=1))

    def test_refuses_an_edited_row(self) -> None:
        with pytest.raises(
            MergedRowsChangedError,
            match=r"Doe2025\.01\.01 Name: last merged 'Leaf', in Airtable now 'Edited'",
        ):
            check_unchanged(MERGED, edited(Name="Edited"))


class TestDocumentFields:
    def test_writes_production_columns(self) -> None:
        assert document_fields(DOCUMENT) == {
            "QuickRef": "Doe2025",
            "PaperID": 75,
            "DocTitle": "A Paper",
            "DocAuthors": "Doe J.; Roe R.",
            "DocAuthors_Short": "Doe & Roe",
            "PublishedDate": "2025-01-01",
            "DOI": "10.1/x",
            "URL": None,
            "DocType": "Journal Article",
            "DocExtractor": ["recStaff"],
            "Systematic Review Docs": "Yes",
        }


class TestRiskFields:
    def test_links_a_leaf_to_its_taxonomy(self) -> None:
        fields = risk_fields(LEAF, document_record_id="recDoc", taxonomy=TAXONOMY)

        assert fields == {
            "Ev_ID": "75.01.01",
            "Document_ID": ["recDoc"],
            "Source_ReadableId": "Doe2025.01.01",
            "Name": "Leaf",
            "Description": "A leaf.",
            "Description_page": None,
            "Additional evidence": '[{"text":"","page":3,"quote":"A quote."}]',
            "CausalTax_Entity (Synced)": ["recAI"],
            "CausalTax_Intent (Synced)": ["recIntentOther"],
            "CausalTax_Timing (Synced)": ["recPost"],
            "Domain Category (Synced)": ["rec7"],
            "Subdomain Category (Synced)": ["rec7.3"],
        }

    def test_leaves_a_group_uncoded(self) -> None:
        fields = risk_fields(GROUP, document_record_id="recDoc", taxonomy=TAXONOMY)

        assert fields["CausalTax_Entity (Synced)"] == []
        assert fields["Subdomain Category (Synced)"] == []


class TestRiskWrites:
    def test_creates_new_rows_and_updates_copied_ones(self) -> None:
        writes = risk_writes(
            PLAN,
            document_record_id="recDoc",
            taxonomy=TAXONOMY,
            existing={"Doe2025.01": "recGroup"},
        )

        assert [fields["Source_ReadableId"] for fields in writes.creates] == [
            "Doe2025.01.01"
        ]
        assert [update.id for update in writes.updates] == ["recGroup"]
        assert writes.stale == []

    def test_reports_rows_the_plan_no_longer_has(self) -> None:
        writes = risk_writes(
            PLAN,
            document_record_id="recDoc",
            taxonomy=TAXONOMY,
            existing={"Doe2025.02": "recGone", "Doe2025a.01": "recOtherPaper"},
        )

        assert writes.stale == ["Doe2025.02"]


class TestParentUpdates:
    def test_links_each_risk_to_its_parent(self) -> None:
        updates = parent_updates(
            PLAN, {"Doe2025.01": "recGroup", "Doe2025.01.01": "recLeaf"}
        )

        assert updates == [
            UpdateRecord(id="recGroup", fields={"Parent": []}),
            UpdateRecord(id="recLeaf", fields={"Parent": ["recGroup"]}),
        ]
