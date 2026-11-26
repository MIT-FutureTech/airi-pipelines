import json

import pytest
from pydantic import ValidationError

from risk_repository.merge.evidence import EvidenceItem
from risk_repository.restructure.evidence import (
    EvidenceSource,
    parse_legacy_evidence,
    parse_page,
    reconcile_evidence,
)
from risk_repository.restructure.sheet import PublishedEvidence


class TestParseLegacyEvidence:
    @pytest.mark.parametrize("raw", [None, "", " ", "[]"])
    def test_reads_absence_as_no_quotes(self, raw: str | None) -> None:
        assert parse_legacy_evidence(raw) == ()

    def test_reads_quotes(self) -> None:
        raw = json.dumps([" First ", "", "Second"])

        assert parse_legacy_evidence(raw) == ("First", "Second")

    def test_rejects_other_shapes(self) -> None:
        with pytest.raises(ValidationError):
            parse_legacy_evidence(json.dumps([{"quote": "First"}]))


class TestParsePage:
    @pytest.mark.parametrize(
        ("text", "page"),
        [("12", 12), (" 7 ", 7), ("12-13", 12), ("12\u201313", 12), ("7; 16", 7)],
    )
    def test_reads_the_first_page(self, text: str, page: int) -> None:
        assert parse_page(text) == page

    @pytest.mark.parametrize("text", ["", "Appendix A.1: Codebook", "p. 4"])
    def test_declines_anything_else(self, text: str) -> None:
        assert parse_page(text) is None


class TestReconcileEvidence:
    def test_no_evidence_anywhere(self) -> None:
        reconciled = reconcile_evidence([], None, [])

        assert reconciled.items == ()
        assert reconciled.source == EvidenceSource.NONE

    def test_takes_published_items_and_pages_when_text_matches(self) -> None:
        reconciled = reconcile_evidence(
            ['"First quote." "Second quote."'],
            None,
            [
                PublishedEvidence(quote="First quote.", page="3"),
                PublishedEvidence(quote="Second  quote", page="5-6"),
            ],
        )

        assert reconciled.source == EvidenceSource.SHEET
        assert reconciled.items == (
            EvidenceItem(text="", page=3, quote="First quote."),
            EvidenceItem(text="", page=5, quote="Second  quote"),
        )

    def test_falls_back_to_the_airtable_page(self) -> None:
        reconciled = reconcile_evidence(
            ["A quote."],
            8,
            [PublishedEvidence(quote="A quote.", page="")],
        )

        assert reconciled.items == (EvidenceItem(text="", page=8, quote="A quote."),)
        assert not reconciled.page_conflict

    def test_reports_a_page_the_sheet_disagrees_with(self) -> None:
        reconciled = reconcile_evidence(
            ["A quote."],
            8,
            [PublishedEvidence(quote="A quote.", page="9")],
        )

        assert reconciled.items == (EvidenceItem(text="", page=9, quote="A quote."),)
        assert reconciled.page_conflict

    def test_reports_unreadable_pages(self) -> None:
        reconciled = reconcile_evidence(
            ["A quote."],
            None,
            [PublishedEvidence(quote="A quote.", page="Appendix A")],
        )

        assert reconciled.items == (EvidenceItem(text="", page=None, quote="A quote."),)
        assert reconciled.unreadable_pages == ("Appendix A",)

    def test_keeps_airtable_items_when_text_differs(self) -> None:
        reconciled = reconcile_evidence(
            ["Shared quote.", "Airtable quote."],
            4,
            [
                PublishedEvidence(quote="Shared quote.", page="2"),
                PublishedEvidence(quote="Sheet quote.", page="3"),
            ],
        )

        assert reconciled.source == EvidenceSource.AIRTABLE
        assert reconciled.items == (
            EvidenceItem(text="", page=4, quote="Shared quote."),
            EvidenceItem(text="", page=4, quote="Airtable quote."),
        )
        assert reconciled.airtable_only == ("Airtable quote.",)
        assert reconciled.sheet_only == ("Sheet quote.",)

    def test_keeps_nothing_when_only_the_sheet_has_evidence(self) -> None:
        reconciled = reconcile_evidence(
            [], None, [PublishedEvidence(quote="Sheet quote.", page="3")]
        )

        assert reconciled.source == EvidenceSource.AIRTABLE
        assert reconciled.items == ()
        assert reconciled.sheet_only == ("Sheet quote.",)
