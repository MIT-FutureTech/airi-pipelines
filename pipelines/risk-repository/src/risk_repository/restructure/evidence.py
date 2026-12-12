import re
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, TypeAdapter

from risk_repository.merge.evidence import EvidenceItem
from risk_repository.restructure.sheet import PublishedEvidence

LEADING_PAGE = re.compile(r"(\d+)\s*(?:[-\u2013;,]\s*\d+\s*)*")
NOT_ALPHANUMERIC = re.compile(r"[^a-z0-9]")

_QUOTES_ADAPTER = TypeAdapter(list[str])


class EvidenceSource(StrEnum):
    NONE = "none"
    SHEET = "sheet"
    AIRTABLE = "airtable"


class ReconciledEvidence(BaseModel, frozen=True):
    """A risk's evidence items, and how Airtable and the published Sheet differ.

    The items come from the Sheet when both hold the same text, since the Sheet has a
    page per item. Otherwise they come from Airtable, and `airtable_only` and
    `sheet_only` list the quotes the other side lacks.
    """

    items: tuple[EvidenceItem, ...]
    source: EvidenceSource
    airtable_only: tuple[str, ...]
    sheet_only: tuple[str, ...]
    unreadable_pages: tuple[str, ...]
    page_conflict: bool


def parse_legacy_evidence(raw: str | None) -> tuple[str, ...]:
    """Read production's evidence: a JSON list of quotes, or blank."""
    if raw is None or not raw.strip():
        return ()
    quotes = _QUOTES_ADAPTER.validate_json(raw)
    return tuple(quote.strip() for quote in quotes if quote.strip())


def parse_page(text: str) -> int | None:
    """Read a published page reference, taking the first page of a range or list."""
    match = LEADING_PAGE.fullmatch(text.strip())
    return int(match[1]) if match else None


def reconcile_evidence(
    quotes: Sequence[str],
    page: int | None,
    published: Sequence[PublishedEvidence],
) -> ReconciledEvidence:
    """Combine a risk's Airtable evidence and page with its published items.

    Text is compared ignoring case, spacing and punctuation, so a quote split
    differently or reformatted still counts as the same.
    """
    if not quotes and not published:
        return ReconciledEvidence(
            items=(),
            source=EvidenceSource.NONE,
            airtable_only=(),
            sheet_only=(),
            unreadable_pages=(),
            page_conflict=False,
        )

    airtable_text = _normalized("".join(quotes))
    sheet_text = _normalized("".join(item.quote for item in published))
    if airtable_text == sheet_text:
        items = tuple(
            EvidenceItem(text="", page=_page(item.page, page), quote=item.quote)
            for item in published
        )
        sheet_pages = {item.page for item in items}
        return ReconciledEvidence(
            items=items,
            source=EvidenceSource.SHEET,
            airtable_only=(),
            sheet_only=(),
            unreadable_pages=tuple(
                item.page
                for item in published
                if item.page and parse_page(item.page) is None
            ),
            page_conflict=page is not None and page not in sheet_pages,
        )

    return ReconciledEvidence(
        items=tuple(EvidenceItem(text="", page=page, quote=quote) for quote in quotes),
        source=EvidenceSource.AIRTABLE,
        airtable_only=tuple(
            quote for quote in quotes if _normalized(quote) not in sheet_text
        ),
        sheet_only=tuple(
            item.quote
            for item in published
            if _normalized(item.quote) not in airtable_text
        ),
        unreadable_pages=(),
        page_conflict=False,
    )


def _page(published: str, fallback: int | None) -> int | None:
    parsed = parse_page(published)
    return fallback if parsed is None else parsed


def _normalized(text: str) -> str:
    return NOT_ALPHANUMERIC.sub("", text.lower())
