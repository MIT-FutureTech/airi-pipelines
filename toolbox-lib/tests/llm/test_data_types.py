from toolbox.llm import PdfFile


class TestPdfFile:
    def test_round_trips_binary_content_through_json(self) -> None:
        file = PdfFile(filename="scan.pdf", content=b"%PDF\xff\xfe")

        assert PdfFile.model_validate_json(file.model_dump_json()) == file
