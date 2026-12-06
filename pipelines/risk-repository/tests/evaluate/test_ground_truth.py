import pytest
from pydantic import ValidationError

from risk_repository.evaluate.ground_truth import (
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
            "Ev_ID": "01.01.00",
            "Document_ID": ["recDoc"],
            "Risk category": "Toxicity",
            **(fields or {}),
        }
    )


def build(*records: GroundTruthRecord) -> list[GroundTruthRisk]:
    return build_ground_truth_risks(
        records, doc_id_to_readable_id=DOCUMENTS, taxonomy=TAXONOMY
    )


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
