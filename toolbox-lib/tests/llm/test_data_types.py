from toolbox.llm import PdfFile, TokenUsage


class TestPdfFile:
    def test_round_trips_binary_content_through_json(self) -> None:
        file = PdfFile(filename="scan.pdf", content=b"%PDF\xff\xfe")

        assert PdfFile.model_validate_json(file.model_dump_json()) == file


class TestTokenUsage:
    def test_loads_usage_saved_without_cache_counts(self) -> None:
        usage = TokenUsage.model_validate_json(
            '{"input_tokens": 10, "output_tokens": 20, "cost_usd": 0.01}'
        )

        assert usage.cache_read_tokens is None
        assert usage.cache_write_tokens is None
