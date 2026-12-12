from collections.abc import Sequence

import pymupdf

from risk_repository.extract import (
    ExtractedRisk,
    ExtractionResult,
    _shrink_large_pdf,
    extract_risks,
    resolve_parents,
)
from toolbox.llm import Message, PdfFile
from toolbox.llm.stub import StubLLMClient


def _no_risks(_messages: Sequence[Message]) -> ExtractionResult:
    return ExtractionResult(risks=[], dimensions=[])


def _pdf_with_sharp_image() -> bytes:
    with pymupdf.open() as document:
        page = document.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2400, 2400), False)
        pixmap.clear_with(200)  # pyright: ignore[reportUnknownMemberType]
        page.insert_image(  # pyright: ignore[reportUnknownMemberType]
            pymupdf.Rect(0, 0, 72, 72), pixmap=pixmap
        )
        return document.tobytes()  # pyright: ignore[reportUnknownMemberType]


class TestExtractRisks:
    async def test_attaches_the_document_to_the_request(self) -> None:
        client = StubLLMClient(_no_risks)
        document = PdfFile(filename="paper.pdf", content=b"%PDF-1.7")

        await extract_risks(client, document)

        [[message]] = client.messages
        assert message.files == (document,)


class TestShrinkLargePdf:
    def test_leaves_a_pdf_within_the_limit_unchanged(self) -> None:
        pdf = _pdf_with_sharp_image()

        assert _shrink_large_pdf(pdf, max_bytes=len(pdf)) == pdf

    def test_downsamples_a_pdf_over_the_limit(self) -> None:
        pdf = _pdf_with_sharp_image()

        shrunk = _shrink_large_pdf(pdf, max_bytes=len(pdf) - 1)

        assert len(shrunk) < len(pdf)


def extracted(name: str, *, parent: str | None) -> ExtractedRisk:
    return ExtractedRisk(
        name=name,
        definition="",
        additional_info=[],
        parent=parent,
        page=1,
        quote="",
        axis_links=[],
    )


class TestResolveParents:
    def test_links_each_risk_to_its_named_parent(self) -> None:
        risks = [
            extracted("Leaf", parent="Branch"),
            extracted("Root", parent=None),
            extracted("Branch", parent="Root"),
        ]

        assert resolve_parents(risks) == [2, None, 1]

    def test_treats_an_empty_parent_as_the_top_level(self) -> None:
        risks = [extracted("Root", parent="")]

        assert resolve_parents(risks) == [None]

    def test_links_a_shared_name_to_its_first_risk(self) -> None:
        risks = [
            extracted("Other", parent=None),
            extracted("Other", parent=None),
            extracted("Leaf", parent="Other"),
        ]

        assert resolve_parents(risks) == [None, None, 0]

    def test_places_a_risk_with_an_unknown_parent_at_the_top_level(self) -> None:
        risks = [extracted("Leaf", parent="Missing")]

        assert resolve_parents(risks) == [None]

    def test_places_a_risk_that_is_its_own_parent_at_the_top_level(self) -> None:
        risks = [extracted("Loop", parent="Loop")]

        assert resolve_parents(risks) == [None]

    def test_places_every_risk_in_or_under_a_loop_at_the_top_level(self) -> None:
        risks = [
            extracted("First", parent="Second"),
            extracted("Second", parent="First"),
            extracted("Leaf", parent="First"),
            extracted("Root", parent=None),
            extracted("Branch", parent="Root"),
        ]

        assert resolve_parents(risks) == [None, None, None, None, 3]
