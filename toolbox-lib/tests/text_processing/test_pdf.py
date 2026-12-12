import pymupdf

from toolbox.text_processing.pdf import downsample_images

ONE_INCH = 72


def _pdf_with_image(*, image_pixels: int, text: str) -> bytes:
    with pymupdf.open() as document:
        page = document.new_page(width=2 * ONE_INCH, height=2 * ONE_INCH)
        pixmap = pymupdf.Pixmap(
            pymupdf.csRGB, pymupdf.IRect(0, 0, image_pixels, image_pixels), False
        )
        pixmap.clear_with(200)
        page.insert_image(pymupdf.Rect(0, 0, ONE_INCH, ONE_INCH), pixmap=pixmap)
        page.insert_text((10, 1.5 * ONE_INCH), text)
        return document.tobytes()


def _image_width(pdf: bytes) -> int:
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        [image] = document[0].get_images()
        return image[2]


def _text(pdf: bytes) -> str:
    with pymupdf.open(stream=pdf, filetype="pdf") as document:
        return document[0].get_text().strip()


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
