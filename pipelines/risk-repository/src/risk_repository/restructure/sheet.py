import csv
import re
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel

EVIDENCE_ROW_ID = re.compile(r"(?P<risk>\d{2,}\.\d{2}\.\d{2})\.?(?P<letter>[a-z])")
RISK_LEVELS = frozenset({"Risk Category", "Risk Sub-Category"})


class PublishedEvidence(BaseModel, frozen=True):
    """One evidence item as the published Sheet shows it, page as written there."""

    quote: str
    page: str


def read_published_evidence(path: Path) -> dict[str, tuple[PublishedEvidence, ...]]:
    """Read each risk's evidence items from a CSV download of the published Sheet.

    A risk row carries its first item inline; any further items sit on rows whose
    Ev_ID adds a letter. Items come back in that order, keyed by the risk's Ev_ID.
    Empty items are dropped.
    """
    with path.open(newline="") as file:
        rows = list(csv.reader(file))
    header_index = next(i for i, row in enumerate(rows) if "Ev_ID" in row)
    header = rows[header_index]
    records = [dict(zip(header, row, strict=True)) for row in rows[header_index + 1 :]]

    inline: dict[str, PublishedEvidence] = {}
    lettered: dict[str, list[tuple[str, PublishedEvidence]]] = defaultdict(list)
    for record in records:
        item = PublishedEvidence(
            quote=record["Additional ev."].strip(),
            page=record["p.AddEv"].strip(),
        )
        if not item.quote:
            continue
        match = EVIDENCE_ROW_ID.fullmatch(record["Ev_ID"])
        if match:
            lettered[match["risk"]].append((match["letter"], item))
        elif record["Category level"] in RISK_LEVELS:
            inline[record["Ev_ID"]] = item

    evidence: dict[str, tuple[PublishedEvidence, ...]] = {}
    for ev_id in inline.keys() | lettered.keys():
        first = (inline[ev_id],) if ev_id in inline else ()
        ordered = sorted(lettered.get(ev_id, []), key=lambda pair: pair[0])
        rest = tuple(item for _, item in ordered)
        evidence[ev_id] = (*first, *rest)
    return evidence
