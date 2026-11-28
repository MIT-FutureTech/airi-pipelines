import csv
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from enum import StrEnum
from pathlib import Path
from string import ascii_lowercase
from typing import TypedDict

from pydantic import BaseModel, TypeAdapter

from risk_repository.export.labels import (
    UNCLASSIFIED_DOMAIN,
    UNCLASSIFIED_SUBDOMAIN,
    CausalAxis,
    causal_label,
    domain_label,
    subdomain_label,
)
from risk_repository.export.sources import ExportDocument, ExportRisk, TaxonomyNames
from risk_repository.merge.evidence import EvidenceItem

_EVIDENCE_ADAPTER = TypeAdapter(list[EvidenceItem])


class EntryType(StrEnum):
    DOCUMENT = "document"
    GROUP = "group"
    RISK = "risk"
    EVIDENCE = "evidence"


class Entry(BaseModel, frozen=True):
    """One row of the published database. The field names are its column headers.

    `parent_entry_id` is the tree parent of a group or risk, or the owner of an
    evidence item. `is_risk` marks a leaf that carries a classification.
    """

    entry_id: str
    parent_entry_id: str | None = None
    entry_type: EntryType
    name: str | None = None
    is_leaf: bool
    is_risk: bool
    document_title: str
    document_ref: str
    document_id: int
    description: str | None = None
    description_page: int | None = None
    evidence_text: str | None = None
    evidence_quote: str | None = None
    evidence_number: int | None = None
    evidence_page: int | None = None
    causal_entity: str | None = None
    causal_intent: str | None = None
    causal_timing: str | None = None
    domain: str | None = None
    subdomain: str | None = None


COLUMNS = list(Entry.model_fields)


class _DocumentColumns(TypedDict):
    document_title: str
    document_ref: str
    document_id: int


class _Coding(BaseModel, frozen=True):
    entity: str | None
    intent: str | None
    timing: str | None
    domain: str | None
    subdomain: str | None

    @property
    def is_empty(self) -> bool:
        return not any(
            (self.entity, self.intent, self.timing, self.domain, self.subdomain)
        )


def build_entries(
    documents: Iterable[ExportDocument],
    risks: Iterable[ExportRisk],
    taxonomy: TaxonomyNames,
) -> list[Entry]:
    """Lay out the published database.

    Each document comes first, then its risks and groups depth first, each followed
    by its evidence.
    """
    documents_by_id = {document.record_id: document for document in documents}
    all_risks = list(risks)
    risks_by_id = {risk.record_id: risk for risk in all_risks}
    _check_unique_ids(all_risks)
    parent_ids = {risk.record_id: _parent_id(risk, risks_by_id) for risk in all_risks}
    has_children = {parent_id for parent_id in parent_ids.values() if parent_id}

    keyed: list[tuple[tuple[int, tuple[int, ...], int], Entry]] = [
        ((document.paper_id, (0, 0), 0), _document_entry(document))
        for document in documents_by_id.values()
    ]
    for risk in all_risks:
        document = _document(risk, documents_by_id)
        path = _path(risk.ev_id, document.paper_id)
        parent_id = parent_ids[risk.record_id]
        entry = _risk_entry(
            risk,
            document=document,
            parent_ev_id=risks_by_id[parent_id].ev_id if parent_id else None,
            is_leaf=risk.record_id not in has_children,
            taxonomy=taxonomy,
        )
        keyed.append(((document.paper_id, path, 0), entry))
        keyed.extend(
            ((document.paper_id, path, evidence.evidence_number or 0), evidence)
            for evidence in _evidence_entries(risk, document)
        )
    keyed.sort(key=lambda pair: pair[0])
    return [entry for _, entry in keyed]


def write_entries(entries: Iterable[Entry], path: Path) -> None:
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {
                column: _cell(value)
                for column, value in entry.model_dump(mode="json").items()
            }
            for entry in entries
        )


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def _check_unique_ids(risks: Sequence[ExportRisk]) -> None:
    counts = Counter(risk.ev_id for risk in risks)
    duplicates = sorted(ev_id for ev_id, count in counts.items() if count > 1)
    if duplicates:
        raise ValueError(f"Ev_IDs used by more than one row: {', '.join(duplicates)}")


def _parent_id(risk: ExportRisk, risks_by_id: Mapping[str, ExportRisk]) -> str | None:
    if not risk.parent_ids:
        return None
    if len(risk.parent_ids) > 1:
        raise ValueError(f"{risk.ev_id} has more than one parent")
    [parent_id] = risk.parent_ids
    if parent_id not in risks_by_id:
        raise ValueError(f"{risk.ev_id} has a parent that is not in the table")
    return parent_id


def _document(
    risk: ExportRisk,
    documents_by_id: Mapping[str, ExportDocument],
) -> ExportDocument:
    if len(risk.document_ids) != 1:
        raise ValueError(f"{risk.ev_id} links to {len(risk.document_ids)} documents")
    [document_id] = risk.document_ids
    return documents_by_id[document_id]


def _path(ev_id: str, paper_id: int) -> tuple[int, ...]:
    paper, *rest = ev_id.split(".")
    if not rest or not all(part.isdigit() for part in (paper, *rest)):
        raise ValueError(f"Malformed Ev_ID {ev_id!r}")
    if int(paper) != paper_id:
        raise ValueError(f"{ev_id} belongs to a document with PaperID {paper_id}")
    return tuple(int(part) for part in rest)


def _document_entry(document: ExportDocument) -> Entry:
    return Entry(
        entry_id=f"{document.paper_id:02d}.00.00",
        entry_type=EntryType.DOCUMENT,
        is_leaf=False,
        is_risk=False,
        **_document_columns(document),
    )


def _risk_entry(
    risk: ExportRisk,
    *,
    document: ExportDocument,
    parent_ev_id: str | None,
    is_leaf: bool,
    taxonomy: TaxonomyNames,
) -> Entry:
    coding = _coding(risk, taxonomy)
    return Entry(
        entry_id=risk.ev_id,
        parent_entry_id=parent_ev_id,
        entry_type=EntryType.RISK if is_leaf else EntryType.GROUP,
        name=risk.name,
        is_leaf=is_leaf,
        is_risk=is_leaf and not coding.is_empty,
        description=risk.description or None,
        description_page=risk.description_page,
        causal_entity=coding.entity,
        causal_intent=coding.intent,
        causal_timing=coding.timing,
        domain=coding.domain,
        subdomain=coding.subdomain,
        **_document_columns(document),
    )


def _evidence_entries(risk: ExportRisk, document: ExportDocument) -> list[Entry]:
    items = (
        _EVIDENCE_ADAPTER.validate_json(risk.additional_evidence)
        if risk.additional_evidence.strip()
        else []
    )
    if len(items) > len(ascii_lowercase):
        raise ValueError(f"{risk.ev_id} has more evidence than letters to number it")
    return [
        Entry(
            entry_id=f"{risk.ev_id}.{ascii_lowercase[number - 1]}",
            parent_entry_id=risk.ev_id,
            entry_type=EntryType.EVIDENCE,
            is_leaf=False,
            is_risk=False,
            evidence_text=item.text or None,
            evidence_quote=item.quote or None,
            evidence_number=number,
            evidence_page=item.page,
            **_document_columns(document),
        )
        for number, item in enumerate(items, start=1)
    ]


def _document_columns(document: ExportDocument) -> _DocumentColumns:
    return {
        "document_title": document.title,
        "document_ref": document.quick_ref,
        "document_id": document.paper_id,
    }


def _coding(risk: ExportRisk, taxonomy: TaxonomyNames) -> _Coding:
    """The risk's published coding.

    A risk coded with a domain but no subdomain that fits is published as that
    domain's `N.X`, whichever way Airtable records it.
    """
    domain = _only(risk.domain_ids, risk, "domain")
    domain_code = taxonomy.domains[domain] if domain else None
    subdomain = _only(risk.subdomain_ids, risk, "subdomain")
    subdomain_code = taxonomy.domains[subdomain] if subdomain else None
    if (
        subdomain_code == UNCLASSIFIED_SUBDOMAIN
        and domain_code is not None
        and domain_code != UNCLASSIFIED_DOMAIN
    ):
        subdomain_code = f"{domain_code}.X"
    return _Coding(
        entity=_causal(CausalAxis.ENTITY, risk.entity_ids, risk, taxonomy),
        intent=_causal(CausalAxis.INTENT, risk.intent_ids, risk, taxonomy),
        timing=_causal(CausalAxis.TIMING, risk.timing_ids, risk, taxonomy),
        domain=domain_label(domain_code) if domain_code else None,
        subdomain=subdomain_label(subdomain_code) if subdomain_code else None,
    )


def _causal(
    axis: CausalAxis,
    record_ids: Sequence[str],
    risk: ExportRisk,
    taxonomy: TaxonomyNames,
) -> str | None:
    record_id = _only(record_ids, risk, axis)
    return causal_label(axis, taxonomy.causal[record_id]) if record_id else None


def _only(record_ids: Sequence[str], risk: ExportRisk, field: str) -> str | None:
    if len(record_ids) > 1:
        raise ValueError(f"{risk.ev_id} links to more than one {field}")
    return record_ids[0] if record_ids else None
