import json

import pytest
from pydantic import ValidationError

from risk_repository.merge.evidence import (
    EvidenceItem,
    ParsedEvidence,
    parse_evidence,
    serialize_evidence,
)

ITEM = EvidenceItem(text="Summary", page=3, quote="A passage.")


class TestParseEvidence:
    @pytest.mark.parametrize("raw", [None, "", "  \n", "[]"])
    def test_reads_absence_as_no_items(self, raw: str | None) -> None:
        assert parse_evidence(raw) == ParsedEvidence(items=(), unstructured=False)

    def test_reads_items(self) -> None:
        raw = json.dumps([{"text": "Summary", "page": 3, "quote": "A passage."}])

        assert parse_evidence(raw) == ParsedEvidence(items=(ITEM,), unstructured=False)

    def test_drops_items_with_no_content(self) -> None:
        raw = json.dumps(
            [
                {"text": "", "page": 4, "quote": " "},
                {"text": "Summary", "page": 3, "quote": "A passage."},
            ]
        )

        assert parse_evidence(raw).items == (ITEM,)

    def test_wraps_prose_as_a_single_quote(self) -> None:
        parsed = parse_evidence("  Some prose from the paper.\n")

        assert parsed == ParsedEvidence(
            items=(
                EvidenceItem(text="", page=None, quote="Some prose from the paper."),
            ),
            unstructured=True,
        )

    def test_rejects_json_of_another_shape(self) -> None:
        with pytest.raises(ValidationError):
            parse_evidence(json.dumps(["just a string"]))


class TestSerializeEvidence:
    def test_writes_nothing_for_no_items(self) -> None:
        assert serialize_evidence(()) == ""

    def test_round_trips(self) -> None:
        items = (ITEM, EvidenceItem(text="", page=None, quote="Another."))

        assert parse_evidence(serialize_evidence(items)).items == items

    def test_writes_production_keys(self) -> None:
        assert json.loads(serialize_evidence((ITEM,))) == [
            {"text": "Summary", "page": 3, "quote": "A passage."}
        ]
