import pytest

from risk_repository.merge.documents import normalize_doi, public_url, short_authors


class TestShortAuthors:
    @pytest.mark.parametrize(
        ("authors", "expected"),
        [
            ("Doe J.J.", "Doe"),
            ("Doe J.; Roe R.", "Doe & Roe"),
            ("Doe J.; Roe R.R.; Poe E.", "Doe, Roe & Poe"),
            (
                "Doe J., Roe R., Poe E.",
                "Doe, Roe & Poe",
            ),
            ("Doe J.; Roe R.; Poe E.; Moe M.", "Doe et al."),
        ],
    )
    def test_follows_production_convention(self, authors: str, expected: str) -> None:
        assert short_authors(authors) == expected

    def test_keeps_multi_word_surnames(self) -> None:
        assert short_authors("Van Doe J., Roe R.") == "Van Doe & Roe"

    @pytest.mark.parametrize("initials", ["M.L.D.", "K.-Y.", "Á."])
    def test_recognizes_initials(self, initials: str) -> None:
        assert short_authors(f"Doe {initials}") == "Doe"

    def test_treats_truncated_lists_as_long(self) -> None:
        authors = "Doe J., Roe R., ...Poe E.-A."

        assert short_authors(authors) == "Doe et al."

    @pytest.mark.parametrize(
        "authors",
        ["Example Lab and Sample Institute", "ACME", "Doe J.; Example Institute"],
    )
    def test_declines_authors_without_initials(self, authors: str) -> None:
        assert short_authors(authors) is None


class TestNormalizeDoi:
    @pytest.mark.parametrize("raw", [None, "", " "])
    def test_reads_absence_as_none(self, raw: str | None) -> None:
        assert normalize_doi(raw) is None

    def test_keeps_a_bare_doi(self) -> None:
        assert normalize_doi(" 10.1145/3630106.3658939 ") == "10.1145/3630106.3658939"

    def test_strips_the_resolver(self) -> None:
        assert normalize_doi("https://doi.org/10.1/x") == "10.1/x"

    def test_converts_arxiv_identifiers(self) -> None:
        assert normalize_doi("arXiv:2412.17686") == "10.48550/arXiv.2412.17686"


class TestPublicUrl:
    def test_keeps_an_open_link(self) -> None:
        url = "http://arxiv.org/abs/2412.17686"

        assert public_url(url, "10.48550/arXiv.2412.17686") == url

    def test_replaces_an_index_link_with_the_doi(self) -> None:
        url = "https://www.scopus.com/pages/publications/85196637663"

        assert public_url(url, "10.1/x") == "https://doi.org/10.1/x"

    def test_keeps_an_index_link_without_a_doi(self) -> None:
        url = "https://www.scopus.com/pages/publications/85196637663"

        assert public_url(url, None) == url

    def test_falls_back_to_the_doi(self) -> None:
        assert public_url(None, "10.1/x") == "https://doi.org/10.1/x"

    def test_reads_absence_as_none(self) -> None:
        assert public_url(" ", None) is None
