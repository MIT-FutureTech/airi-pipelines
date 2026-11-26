import json

from pydantic import BaseModel, TypeAdapter


class EvidenceItem(BaseModel, frozen=True):
    """One piece of additional evidence for a risk.

    `quote` is the passage from the paper and `text` an optional summary of it.
    """

    text: str
    page: int | None
    quote: str


class ParsedEvidence(BaseModel, frozen=True):
    """`unstructured` is set when the source held prose rather than a list of items."""

    items: tuple[EvidenceItem, ...]
    unstructured: bool


_ITEMS_ADAPTER = TypeAdapter(list[EvidenceItem])


def parse_evidence(raw: str | None) -> ParsedEvidence:
    """Read a JSON list of evidence items, dropping items with no content.

    Prose that is not JSON becomes a single quote with no page.
    """
    if raw is None or not raw.strip():
        return ParsedEvidence(items=(), unstructured=False)
    try:
        decoded = json.loads(raw)
    except json.JSONDecodeError:
        return ParsedEvidence(
            items=(EvidenceItem(text="", page=None, quote=raw.strip()),),
            unstructured=True,
        )
    items = _ITEMS_ADAPTER.validate_python(decoded)
    return ParsedEvidence(
        items=tuple(item for item in items if item.text.strip() or item.quote.strip()),
        unstructured=False,
    )


def serialize_evidence(items: tuple[EvidenceItem, ...]) -> str:
    """Encode items as production stores them: a JSON list, or blank if empty."""
    if not items:
        return ""
    return _ITEMS_ADAPTER.dump_json(list(items)).decode()
