from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple, cast

import pymupdf
import pymupdf4llm  # pyright: ignore[reportMissingTypeStubs]

PdfInput = Path | pymupdf.Document


type _RawPyMuPDFBlock = tuple[float, float, float, float, str, int, int]


class _PyMuPDFBlock(NamedTuple):
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    block_number: int
    block_type: int


def extract_paragraphs(
    pdf: PdfInput,
    remove_newlines: bool = True,
    pages: Iterable[int] | None = None,
) -> list[str]:
    paragraphs: list[str] = []
    with pymupdf.open(pdf) as document:
        if pages is None:
            pages = range(len(document))
        for page_number in pages:
            page = document[page_number]
            raw_blocks = cast(
                list[_RawPyMuPDFBlock],
                page.get_text_blocks(sort=True),  # pyright: ignore[reportUnknownMemberType]
            )
            for raw_block in raw_blocks:
                block = _PyMuPDFBlock(*raw_block)
                para = block.text.strip()
                if remove_newlines:
                    para = para.replace("\n", " ")
                paragraphs.append(para)
    return paragraphs


def downsample_images(
    pdf: bytes,
    *,
    target_dpi: int,
    jpeg_quality: int,
) -> bytes:
    """Recompress a PDF's images as JPEGs, downsampling those sharper than target_dpi.

    PyMuPDF downsamples by whole-number factors, so an image can end up as much as
    twice as sharp as target_dpi. The text is unchanged.
    """
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        document.rewrite_images(  # pyright: ignore[reportUnknownMemberType]
            dpi_threshold=target_dpi + 1,
            dpi_target=target_dpi,
            quality=jpeg_quality,
        )
        # See here for an explanation of these parameters:
        # https://pymupdf.readthedocs.io/en/latest/classes/document/saving.html#Document.save
        return document.tobytes(  # pyright: ignore[reportUnknownMemberType]
            garbage=4, deflate=True, clean=True
        )


def convert_to_markdown(
    pdf: PdfInput,
    pages: Iterable[int] | None = None,
) -> str:
    return cast(
        str,
        pymupdf4llm.to_markdown(  # pyright: ignore[reportUnknownMemberType]
            pdf, pages=pages
        ),
    )
