import re
from enum import StrEnum

INITIALS = re.compile(r"(?:[^\W\d_]\.-?)+")
ARXIV_PREFIX = "arXiv:"
ARXIV_DOI_PREFIX = "10.48550/arXiv."
DOI_RESOLVER = "https://doi.org/"
TRUNCATION_MARK = "..."


class DocType(StrEnum):
    PREPRINT = "Preprint"
    JOURNAL_ARTICLE = "Journal Article"
    CONFERENCE_PAPER = "Conference Paper"


SCREENING_DOC_TYPES = {
    "Preprint": DocType.PREPRINT,
    "Article": DocType.JOURNAL_ARTICLE,
    "Conference paper": DocType.CONFERENCE_PAPER,
    "Review": DocType.JOURNAL_ARTICLE,
}


def short_authors(authors: str) -> str | None:
    """Abbreviate a list of authors the way production cites them.

    One to three surnames are listed in full and four or more become "First et al.".
    Expects each author as "Surname Initials.", separated by semicolons or commas.
    Returns None if any author does not have that form.
    """
    separator = ";" if ";" in authors else ","
    names = [name.strip() for name in authors.split(separator) if name.strip()]
    surnames = [_surname(name.removeprefix(TRUNCATION_MARK)) for name in names]
    if not surnames or None in surnames:
        return None
    listed = [surname for surname in surnames if surname is not None]
    if len(listed) >= 4 or TRUNCATION_MARK in authors:
        return f"{listed[0]} et al."
    if len(listed) == 1:
        return listed[0]
    return f"{', '.join(listed[:-1])} & {listed[-1]}"


def _surname(name: str) -> str | None:
    *surname, initials = name.split()
    if not surname or not INITIALS.fullmatch(initials):
        return None
    return " ".join(surname)


def normalize_doi(raw: str | None) -> str | None:
    """Write a DOI bare, and arXiv identifiers as their DataCite DOIs."""
    if raw is None or not raw.strip():
        return None
    doi = raw.strip().removeprefix(DOI_RESOLVER)
    if doi.startswith(ARXIV_PREFIX):
        return ARXIV_DOI_PREFIX + doi.removeprefix(ARXIV_PREFIX)
    return doi


def public_url(raw: str | None, doi: str | None) -> str | None:
    """Prefer a link anyone can open over a link to a subscription index."""
    url = raw.strip() if raw is not None and raw.strip() else None
    if doi is not None and (url is None or _is_index_link(url)):
        return DOI_RESOLVER + doi
    return url


def _is_index_link(url: str) -> bool:
    return "scopus.com/" in url
