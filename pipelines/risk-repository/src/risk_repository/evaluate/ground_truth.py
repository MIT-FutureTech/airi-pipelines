import logging
from collections.abc import Iterable, Mapping
from enum import StrEnum

from pydantic import BaseModel, Field, TypeAdapter, field_validator

from risk_repository.export.sources import TaxonomyRecords, fetch_taxonomy_records
from risk_repository.merge.evidence import EvidenceItem
from risk_repository.merge.settings import (
    DEFAULT_CAUSAL_TAXONOMY_TABLE,
    DEFAULT_DOMAIN_TAXONOMY_TABLE,
)
from risk_repository.screen import Decision
from toolbox.airtable import AirtableClient, Table

logger = logging.getLogger(__name__)

_EVIDENCE_ADAPTER = TypeAdapter(list[EvidenceItem])
_EV_ID_ADAPTER = TypeAdapter(str)


class CategoryLevel(StrEnum):
    CATEGORY = "category"
    SUBCATEGORY = "subcategory"


class GroundTruthRecord(BaseModel):
    """Risk record with linked-record IDs not yet resolved to values."""

    record_id: str
    ev_id: str = Field(validation_alias="Ev_ID")
    parent_ids: list[str] = Field(default_factory=list, validation_alias="Parent")
    document_ids: list[str] = Field(validation_alias="Document_ID")
    name: str = Field(validation_alias="Name")
    description: str | None = Field(None, validation_alias="Description_Clean")
    quote: str | None = Field(None, validation_alias="Description")
    additional_evidence_raw: str | None = Field(
        None, validation_alias="Additional evidence"
    )
    page: int | None = Field(None, validation_alias="Description_page")
    entity_ids: list[str] = Field(
        default_factory=list, validation_alias="CausalTax_Entity (Synced)"
    )
    intent_ids: list[str] = Field(
        default_factory=list, validation_alias="CausalTax_Intent (Synced)"
    )
    timing_ids: list[str] = Field(
        default_factory=list, validation_alias="CausalTax_Timing (Synced)"
    )
    domain_ids: list[str] = Field(
        default_factory=list, validation_alias="Domain Category (Synced)"
    )
    subdomain_ids: list[str] = Field(
        default_factory=list, validation_alias="Subdomain Category (Synced)"
    )


class GroundTruthDocument(BaseModel):
    record_id: str
    readable_id: str = Field(validation_alias="QuickRef")
    screening_result: Decision | None = Field(
        default=None,
        validation_alias="ScreeningResult",
    )

    @field_validator("screening_result", mode="before")
    @classmethod
    def normalize_case(cls, value: str | None) -> str | None:
        if isinstance(value, str):
            return value.lower()
        return value


class GroundTruthContent(BaseModel):
    """What one row of the table says about a risk or a group of risks."""

    ev_id: str
    name: str
    description: str
    quote: str | None
    additional_evidence: tuple[EvidenceItem, ...]
    page: int | None


class GroundTruthRisk(GroundTruthContent):
    """A row of the table, which may be a group of risks.

    `ancestors` are the groups above it, outermost first. `is_risk` marks a leaf
    with any taxonomy link, including one recording that it could not be classified.
    """

    document_readable_id: str
    ancestors: tuple[GroundTruthContent, ...]
    is_leaf: bool
    is_risk: bool
    entity: str | None
    intent: str | None
    timing: str | None
    subdomain_code: str | None

    @property
    def level(self) -> CategoryLevel:
        """The pipeline extracts two levels, so a row below the top level counts as a
        subcategory however deep it is."""
        return CategoryLevel.SUBCATEGORY if self.ancestors else CategoryLevel.CATEGORY


class GroundTruth(BaseModel):
    documents: list[GroundTruthDocument]
    risks: list[GroundTruthRisk]

    def risks_by_document(self) -> dict[str, list[GroundTruthRisk]]:
        by_doc: dict[str, list[GroundTruthRisk]] = {}
        for risk in self.risks:
            by_doc.setdefault(risk.document_readable_id, []).append(risk)
        return by_doc


async def fetch_ground_truth_risks(
    client: AirtableClient,
    *,
    base_id: str,
    view: str | None,
) -> list[GroundTruthRisk]:
    """Read curated risks, optionally narrowed to an Airtable view.

    The whole table is read regardless, since a row's groups and children may lie
    outside the view.
    """
    doc_id_to_readable_id = await _fetch_id_map(client, base_id)
    taxonomy = await fetch_taxonomy_records(
        client,
        base_id=base_id,
        causal_table=DEFAULT_CAUSAL_TAXONOMY_TABLE,
        domain_table=DEFAULT_DOMAIN_TAXONOMY_TABLE,
    )
    table = Table(client, base_id=base_id, table_name="AI Risk Database")
    records = [
        GroundTruthRecord.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate()
    ]
    risks = build_ground_truth_risks(
        records, doc_id_to_readable_id=doc_id_to_readable_id, taxonomy=taxonomy
    )
    if view is None:
        return risks
    in_view = {
        _EV_ID_ADAPTER.validate_python(record.fields["Ev_ID"])
        async for record in table.iterate(view=view, fields=["Ev_ID"])
    }
    return [risk for risk in risks if risk.ev_id in in_view]


async def fetch_ground_truth(
    client: AirtableClient,
    *,
    base_id: str,
    documents_table_name: str,
) -> GroundTruth:
    documents = await fetch_ground_truth_documents(
        client=client,
        base_id=base_id,
        documents_table_name=documents_table_name,
    )
    risks = await fetch_ground_truth_risks(client, base_id=base_id, view=None)
    logger.info(f"Loaded ground truth: {len(documents)} documents, {len(risks)} risks")
    return GroundTruth(documents=documents, risks=risks)


async def _fetch_id_map(
    client: AirtableClient,
    base_id: str,
) -> dict[str, str]:
    """Map record IDs in the production Documents table to readable ones.

    The AI Risk Database table links to Documents via record IDs, so this
    mapping must always come from the production table regardless of which
    table is used for ground truth documents.
    """

    class _RecordModel(BaseModel):
        readable_id: str = Field(validation_alias="QuickRef")

    table = Table(client, base_id=base_id, table_name="Documents")
    result: dict[str, str] = {}
    async for raw_record in table.iterate(fields=["QuickRef"]):
        record = _RecordModel.model_validate(raw_record.fields)
        result[raw_record.id] = record.readable_id
    return result


async def fetch_ground_truth_documents(
    client: AirtableClient,
    *,
    base_id: str,
    documents_table_name: str,
) -> list[GroundTruthDocument]:
    table = Table(client, base_id=base_id, table_name=documents_table_name)
    documents: list[GroundTruthDocument] = []
    async for record in table.iterate(fields=["QuickRef", "ScreeningResult"]):
        doc = GroundTruthDocument.model_validate(
            {"record_id": record.id, **record.fields}
        )
        documents.append(doc)
    return documents


class _ScreeningReview(BaseModel):
    record_id: str
    human_include_1: str | None = None
    human_include_2: str | None = None


def _review_decision(value: str | None) -> Decision | None:
    match value:
        case "Include":
            return Decision.INCLUDE
        case "Exclude":
            return Decision.EXCLUDE
        case _:
            return None


def _ground_truth_from_reviews(review: _ScreeningReview) -> Decision | None:
    """Combine two human reviewers into a ground-truth decision using OR.

    Includes when at least one reviewer included; excludes when at least one
    reviewer decided and none included; None when neither reviewer decided.
    """
    decisions = [
        d
        for d in (
            _review_decision(review.human_include_1),
            _review_decision(review.human_include_2),
        )
        if d is not None
    ]
    if not decisions:
        return None
    if Decision.INCLUDE in decisions:
        return Decision.INCLUDE
    return Decision.EXCLUDE


async def fetch_screening_ground_truth(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> dict[str, Decision | None]:
    """Map each screening-table record ID to its human ground-truth decision."""
    table = Table(client, base_id=base_id, table_name=table_name)
    ground_truth: dict[str, Decision | None] = {}
    async for record in table.iterate(fields=["human_include_1", "human_include_2"]):
        review = _ScreeningReview.model_validate(
            {"record_id": record.id, **record.fields}
        )
        ground_truth[record.id] = _ground_truth_from_reviews(review)
    return ground_truth


def _parse_causal_name(name: str) -> str | None:
    name = name.strip()
    if name == "Not coded":
        return None
    return name


def _parse_subdomain_code(code: str) -> str | None:
    if code == "X.1":
        return None
    return code


def _resolve_causal(ids: list[str], taxonomy: TaxonomyRecords) -> str | None:
    if not ids:
        return None
    return _parse_causal_name(taxonomy.causal[ids[0]].name)


def _resolve_subdomain(ids: list[str], taxonomy: TaxonomyRecords) -> str | None:
    if not ids:
        return None
    return _parse_subdomain_code(taxonomy.domains[ids[0]].code)


def _parse_additional_evidence(value: str | None) -> tuple[EvidenceItem, ...]:
    if not value or not value.strip():
        return ()
    return tuple(_EVIDENCE_ADAPTER.validate_json(value))


def build_ground_truth_risks(
    records: Iterable[GroundTruthRecord],
    *,
    doc_id_to_readable_id: Mapping[str, str],
    taxonomy: TaxonomyRecords,
) -> list[GroundTruthRisk]:
    """Read every row of the table, each with the groups above it.

    `records` must be the whole table, so that every row's parent is among them.
    """
    by_id = {record.record_id: record for record in records}
    parent_ids = {record.record_id: _parent_id(record) for record in by_id.values()}
    groups = set(parent_ids.values())
    return [
        GroundTruthRisk(
            ev_id=raw.ev_id,
            name=raw.name,
            description=raw.description or "",
            quote=raw.quote,
            additional_evidence=_parse_additional_evidence(raw.additional_evidence_raw),
            page=raw.page,
            document_readable_id=doc_id_to_readable_id[raw.document_ids[0]],
            ancestors=_ancestors(raw, by_id, parent_ids),
            is_leaf=raw.record_id not in groups,
            is_risk=raw.record_id not in groups and _has_links(raw),
            entity=_resolve_causal(raw.entity_ids, taxonomy),
            intent=_resolve_causal(raw.intent_ids, taxonomy),
            timing=_resolve_causal(raw.timing_ids, taxonomy),
            subdomain_code=_resolve_subdomain(raw.subdomain_ids, taxonomy),
        )
        for raw in by_id.values()
    ]


def _has_links(record: GroundTruthRecord) -> bool:
    return any(
        (
            record.entity_ids,
            record.intent_ids,
            record.timing_ids,
            record.domain_ids,
            record.subdomain_ids,
        )
    )


def _parent_id(record: GroundTruthRecord) -> str | None:
    if len(record.parent_ids) > 1:
        raise ValueError(f"{record.ev_id} has more than one parent")
    return record.parent_ids[0] if record.parent_ids else None


def _ancestors(
    record: GroundTruthRecord,
    by_id: Mapping[str, GroundTruthRecord],
    parent_ids: Mapping[str, str | None],
) -> tuple[GroundTruthContent, ...]:
    chain: list[GroundTruthContent] = []
    seen = {record.record_id}
    parent_id = parent_ids[record.record_id]
    while parent_id is not None:
        if parent_id in seen:
            raise ValueError(f"The groups above {record.ev_id} form a cycle")
        seen.add(parent_id)
        parent = by_id[parent_id]
        chain.append(_content(parent))
        parent_id = parent_ids[parent_id]
    chain.reverse()
    return tuple(chain)


def _content(record: GroundTruthRecord) -> GroundTruthContent:
    return GroundTruthContent(
        ev_id=record.ev_id,
        name=record.name,
        description=record.description or "",
        quote=record.quote,
        additional_evidence=_parse_additional_evidence(record.additional_evidence_raw),
        page=record.page,
    )
