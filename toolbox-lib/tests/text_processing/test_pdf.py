from typing import NamedTuple, cast

import pymupdf

from toolbox.text_processing.pdf import downsample_images

ONE_INCH = 72

type _PageImageTuple = tuple[int, int, int, int, int, str, str, str, str]


class _PageImage(NamedTuple):
    xref: int
    smask: int
    width: int
    height: int
    bits_per_component: int
    colorspace: str
    alternate_colorspace: str
    name: str
    filter: str


def _pdf_with_image(*, image_pixels: int, text: str) -> bytes:
    with pymupdf.open() as document:
        page = document.new_page(width=2 * ONE_INCH, height=2 * ONE_INCH)
        pixmap = pymupdf.Pixmap(
            pymupdf.csRGB, pymupdf.IRect(0, 0, image_pixels, image_pixels), False
        )
        pixmap.clear_with(200)  # pyright: ignore[reportUnknownMemberType]
        page.insert_image(  # pyright: ignore[reportUnknownMemberType]
            pymupdf.Rect(0, 0, ONE_INCH, ONE_INCH), pixmap=pixmap
        )
        page.insert_text(  # pyright: ignore[reportUnknownMemberType]
            (10, 1.5 * ONE_INCH), text
        )
        return document.tobytes()  # pyright: ignore[reportUnknownMemberType]


def _image_width(pdf: bytes) -> int:
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        raw_images = cast(list[_PageImageTuple], document[0].get_images())
    [image] = [_PageImage(*raw_image) for raw_image in raw_images]
    return image.width


def _text(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        text = cast(
            str,
            document[0].get_text(),  # pyright: ignore[reportUnknownMemberType]
        )
    return text.strip()


class TestDownsampleImages:
    def test_shrinks_images_sharper_than_the_target(self) -> None:
        pdf = _pdf_with_image(image_pixels=2400, text="Risk taxonomy")

        smaller = downsample_images(pdf, target_dpi=150, jpeg_quality=80)

        assert _image_width(smaller) < 2400
        assert len(smaller) < len(pdf)

    def test_keeps_the_resolution_of_images_within_the_target(self) -> None:
        pdf = _pdf_with_image(image_pixels=100, text="Risk taxonomy")

        smaller = downsample_images(pdf, target_dpi=150, jpeg_quality=80)

        assert _image_width(smaller) == 100

    def test_keeps_the_text(self) -> None:
        pdf = _pdf_with_image(image_pixels=2400, text="Risk taxonomy")

        smaller = downsample_images(pdf, target_dpi=150, jpeg_quality=80)

        assert _text(smaller) == "Risk taxonomy"
