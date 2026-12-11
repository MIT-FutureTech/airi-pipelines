from collections.abc import Sequence

import pymupdf

from risk_repository.extract import ExtractionResult, _shrink_large_pdf, extract_risks
from toolbox.llm import Message, PdfFile
from toolbox.llm.stub import StubLLMClient


def _no_risks(_messages: Sequence[Message]) -> ExtractionResult:
    return ExtractionResult(risks=[])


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

        [[_system, user]] = client.messages
        assert user.files == (document,)


class TestShrinkLargePdf:
    def test_leaves_a_pdf_within_the_limit_unchanged(self) -> None:
        pdf = _pdf_with_sharp_image()

        assert _shrink_large_pdf(pdf, max_bytes=len(pdf)) == pdf

    def test_downsamples_a_pdf_over_the_limit(self) -> None:
        pdf = _pdf_with_sharp_image()

        shrunk = _shrink_large_pdf(pdf, max_bytes=len(pdf) - 1)

        assert len(shrunk) < len(pdf)
