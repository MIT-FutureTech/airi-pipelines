import pytest
from pydantic import ValidationError

from risk_repository.evaluate.ground_truth import (
    CategoryLevel,
    GroundTruthRecord,
    GroundTruthRisk,
    build_ground_truth_risks,
)
from risk_repository.export.sources import TaxonomyRecords, TaxonomyTerm
from risk_repository.merge.evidence import EvidenceItem
from risk_repository.merge.taxonomy import CausalEntry
from toolbox.airtable import JsonValue

DOCUMENTS = {"recDoc": "Doe2025"}
TAXONOMY = TaxonomyRecords(
    causal={
        record_id: CausalEntry(record_id=record_id, name=name, axis=axis)
        for record_id, name, axis in [
            ("recHuman", "Human", "Entity"),
            ("recIntentOther", "Other ", "Intent"),
            ("recPre", "Pre-deployment", "Timing"),
            ("recNotCoded", "Not coded", None),
        ]
    },
    domains={
        f"rec{code}": TaxonomyTerm(record_id=f"rec{code}", code=code, name=name)
        for code, name in [
            ("1", "Discrimination & Toxicity"),
            ("1.2", "Exposure to toxic content"),
            ("X.1", "Subdomain not coded"),
        ]
    },
)


def record(fields: dict[str, JsonValue] | None = None) -> GroundTruthRecord:
    return GroundTruthRecord.model_validate(
        {
            "record_id": "recRisk",
            "Ev_ID": "01.01.00",
            "Document_ID": ["recDoc"],
            "Name": "Toxicity",
            **(fields or {}),
        }
    )


GROUP = record(
    {
        "record_id": "recGroup",
        "Ev_ID": "01.01.00",
        "Name": "Harms",
        "Description_Clean": "Ways models harm people.",
    }
)
SUBGROUP = record(
    {
        "record_id": "recSubgroup",
        "Ev_ID": "01.01.01",
        "Name": "Toxicity",
        "Parent": ["recGroup"],
    }
)
LEAF = record(
    {
        "record_id": "recLeaf",
        "Ev_ID": "01.01.01.01",
        "Name": "Slurs",
        "Parent": ["recSubgroup"],
    }
)


def build(*records: GroundTruthRecord) -> list[GroundTruthRisk]:
    return build_ground_truth_risks(
        records, doc_id_to_readable_id=DOCUMENTS, taxonomy=TAXONOMY
    )


def by_ev_id(risks: list[GroundTruthRisk]) -> dict[str, GroundTruthRisk]:
    return {risk.ev_id: risk for risk in risks}


class TestBuildGroundTruthRisks:
    def test_names_the_document(self) -> None:
        [risk] = build(record())

        assert risk.document_readable_id == "Doe2025"

    def test_resolves_the_synced_taxonomy_links(self) -> None:
        [risk] = build(
            record(
                {
                    "CausalTax_Entity (Synced)": ["recHuman"],
                    "CausalTax_Intent (Synced)": ["recIntentOther"],
                    "CausalTax_Timing (Synced)": ["recPre"],
                    "Subdomain Category (Synced)": ["rec1.2"],
                }
            )
        )

        assert (risk.entity, risk.intent, risk.timing, risk.subdomain_code) == (
            "Human",
            "Other",
            "Pre-deployment",
            "1.2",
        )

    def test_leaves_a_risk_without_links_uncoded(self) -> None:
        [risk] = build(record())

        assert (risk.entity, risk.intent, risk.timing, risk.subdomain_code) == (
            None,
            None,
            None,
            None,
        )

    def test_reads_not_coded_as_uncoded(self) -> None:
        [risk] = build(
            record(
                {
                    "CausalTax_Entity (Synced)": ["recNotCoded"],
                    "Subdomain Category (Synced)": ["recX.1"],
                }
            )
        )

        assert (risk.entity, risk.subdomain_code) == (None, None)

    def test_reads_evidence_items(self) -> None:
        [risk] = build(
            record(
                {
                    "Additional evidence": (
                        '[{"text": "", "page": 4, "quote": "Models leak data."}]'
                    )
                }
            )
        )

        assert risk.additional_evidence == (
            EvidenceItem(text="", page=4, quote="Models leak data."),
        )

    def test_reads_blank_evidence_as_none(self) -> None:
        [risk] = build(record({"Additional evidence": " "}))

        assert risk.additional_evidence == ()

    def test_rejects_evidence_that_is_not_items(self) -> None:
        with pytest.raises(ValidationError):
            build(record({"Additional evidence": '["Models leak data."]'}))


class TestTree:
    def test_lists_the_groups_above_a_row_outermost_first(self) -> None:
        leaf = by_ev_id(build(LEAF, SUBGROUP, GROUP))["01.01.01.01"]

        assert [group.name for group in leaf.ancestors] == ["Harms", "Toxicity"]

    def test_gives_each_group_its_content(self) -> None:
        leaf = by_ev_id(build(LEAF, SUBGROUP, GROUP))["01.01.01.01"]

        assert leaf.ancestors[0].description == "Ways models harm people."

    def test_marks_only_rows_without_children_as_leaves(self) -> None:
        risks = build(LEAF, SUBGROUP, GROUP)

        assert {risk.ev_id: risk.is_leaf for risk in risks} == {
            "01.01.00": False,
            "01.01.01": False,
            "01.01.01.01": True,
        }

    def test_counts_only_top_level_rows_as_categories(self) -> None:
        risks = build(LEAF, SUBGROUP, GROUP)

        assert {risk.ev_id: risk.level for risk in risks} == {
            "01.01.00": CategoryLevel.CATEGORY,
            "01.01.01": CategoryLevel.SUBCATEGORY,
            "01.01.01.01": CategoryLevel.SUBCATEGORY,
        }

    def test_rejects_a_row_with_two_parents(self) -> None:
        twice_parented = record(
            {
                "record_id": "recLeaf",
                "Ev_ID": "01.01.01.01",
                "Parent": ["recGroup", "recSubgroup"],
            }
        )

        with pytest.raises(ValueError, match="has more than one parent"):
            build(twice_parented, SUBGROUP, GROUP)

    def test_rejects_a_cycle(self) -> None:
        first = record({"record_id": "recA", "Ev_ID": "01.01.00", "Parent": ["recB"]})
        second = record({"record_id": "recB", "Ev_ID": "01.02.00", "Parent": ["recA"]})

        with pytest.raises(ValueError, match="cycle"):
            build(first, second)


class TestIsRisk:
    def test_counts_a_coded_leaf(self) -> None:
        [risk] = build(record({"CausalTax_Entity (Synced)": ["recHuman"]}))

        assert risk.is_risk

    def test_counts_a_leaf_recorded_as_unclassifiable(self) -> None:
        [risk] = build(record({"Subdomain Category (Synced)": ["recX.1"]}))

        assert risk.is_risk

    def test_skips_an_uncoded_leaf(self) -> None:
        [risk] = build(record())

        assert not risk.is_risk

    def test_skips_a_coded_group(self) -> None:
        coded_group = record(
            {
                "record_id": "recGroup",
                "Ev_ID": "01.01.00",
                "Domain Category (Synced)": ["rec1"],
            }
        )
        child = record(
            {"record_id": "recLeaf", "Ev_ID": "01.01.01", "Parent": ["recGroup"]}
        )

        risks = by_ev_id(build(coded_group, child))

        assert not risks["01.01.00"].is_risk
