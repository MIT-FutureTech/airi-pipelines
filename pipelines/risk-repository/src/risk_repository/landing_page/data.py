from collections.abc import Iterable

from pydantic import BaseModel

from risk_repository.export.entries import NOT_CODED, Entry, EntryType
from risk_repository.landing_page.documents import DocumentDetails
from risk_repository.landing_page.taxonomy import CausalTerm, DomainTerm
from risk_repository.merge.taxonomy import ENTITY_AXIS, INTENT_AXIS, TIMING_AXIS

UNCODED_DOMAINS = {"X", "X.1"}


class PageDocument(BaseModel, frozen=True):
    id: int
    ref: str
    title: str
    authors: str
    year: int
    url: str | None


class PageEntry(BaseModel, frozen=True):
    """A risk or a group of risks. A field left empty means it was not coded."""

    id: str
    parent_id: str | None
    document_id: int
    name: str
    description: str | None
    is_risk: bool
    entity: str | None
    intent: str | None
    timing: str | None
    domain_code: str | None
    subdomain_code: str | None


class CausalValue(BaseModel, frozen=True):
    name: str
    description: str


class CausalAxis(BaseModel, frozen=True):
    name: str
    values: list[CausalValue]


class Subdomain(BaseModel, frozen=True):
    code: str
    name: str
    description: str


class Domain(BaseModel, frozen=True):
    code: str
    name: str
    subdomains: list[Subdomain]


class PageData(BaseModel, frozen=True):
    """Everything the landing page shows about the database and its taxonomies."""

    documents: list[PageDocument]
    entries: list[PageEntry]
    causal_taxonomy: list[CausalAxis]
    domain_taxonomy: list[Domain]


def build_page_data(
    entries: Iterable[Entry],
    *,
    document_details: Iterable[DocumentDetails],
    causal_terms: Iterable[CausalTerm],
    domain_terms: Iterable[DomainTerm],
) -> PageData:
    all_entries = list(entries)
    details = {detail.paper_id: detail for detail in document_details}
    return PageData(
        documents=[
            _page_document(entry, details)
            for entry in all_entries
            if entry.entry_type == EntryType.DOCUMENT
        ],
        entries=[
            _page_entry(entry)
            for entry in all_entries
            if entry.entry_type in (EntryType.GROUP, EntryType.RISK)
        ],
        causal_taxonomy=_causal_taxonomy(list(causal_terms)),
        domain_taxonomy=_domain_taxonomy(list(domain_terms)),
    )


def _page_document(entry: Entry, details: dict[int, DocumentDetails]) -> PageDocument:
    if entry.document_id not in details:
        raise ValueError(f"{entry.document_ref} has no citation details")
    detail = details[entry.document_id]
    return PageDocument(
        id=entry.document_id,
        ref=entry.document_ref,
        title=entry.document_title,
        authors=detail.authors,
        year=detail.published.year,
        url=detail.url,
    )


def _page_entry(entry: Entry) -> PageEntry:
    if entry.name is None:
        raise ValueError(f"{entry.entry_id} has no name")
    return PageEntry(
        id=entry.entry_id,
        parent_id=entry.parent_entry_id,
        document_id=entry.document_id,
        name=entry.name,
        description=entry.description,
        is_risk=entry.is_risk,
        entity=_causal_value(entry.causal_entity),
        intent=_causal_value(entry.causal_intent),
        timing=_causal_value(entry.causal_timing),
        domain_code=_domain_code(entry.domain_code),
        subdomain_code=_domain_code(entry.subdomain_code),
    )


def _causal_value(value: str | None) -> str | None:
    return None if value == NOT_CODED else value


def _domain_code(code: str | None) -> str | None:
    return None if code in UNCODED_DOMAINS else code


def _causal_taxonomy(terms: list[CausalTerm]) -> list[CausalAxis]:
    axes = {term.name: term for term in terms if term.axis is None}
    return [
        CausalAxis(
            name=axis,
            values=_causal_values(axis, axes[axis].children, terms),
        )
        for axis in (ENTITY_AXIS, INTENT_AXIS, TIMING_AXIS)
    ]


def _causal_values(
    axis: str, children: str, terms: list[CausalTerm]
) -> list[CausalValue]:
    values = {term.name: term for term in terms if term.axis == axis}
    order = [name.strip() for name in children.split(",")]
    if sorted(order) != sorted(values):
        raise ValueError(f"{axis} lists {order} as its values, but has {list(values)}")
    return [
        CausalValue(name=name, description=values[name].description) for name in order
    ]


def _domain_taxonomy(terms: list[DomainTerm]) -> list[Domain]:
    coded = sorted(
        (term for term in terms if term.code not in UNCODED_DOMAINS),
        key=lambda term: term.code,
    )
    return [
        Domain(
            code=domain.code,
            name=domain.name,
            subdomains=[
                Subdomain(code=term.code, name=term.name, description=term.description)
                for term in coded
                if term.code.startswith(f"{domain.code}.")
            ],
        )
        for domain in coded
        if "." not in domain.code
    ]
