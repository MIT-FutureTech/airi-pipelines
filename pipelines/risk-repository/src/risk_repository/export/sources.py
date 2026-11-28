import logging

from pydantic import BaseModel, Field

from risk_repository.merge.taxonomy import CausalEntry, DomainEntry
from toolbox.airtable import AirtableClient, Table

logger = logging.getLogger(__name__)


class ExportDocument(BaseModel, frozen=True, validate_by_name=True):
    """A row of the production Documents table."""

    record_id: str
    quick_ref: str = Field(validation_alias="QuickRef")
    paper_id: int = Field(validation_alias="PaperID")
    title: str = Field(validation_alias="DocTitle")


class ExportRisk(BaseModel, frozen=True, validate_by_name=True):
    """A row of the production AI Risk Database table, in its tree shape.

    The taxonomy fields hold record IDs in the taxonomy tables.
    """

    record_id: str
    ev_id: str = Field(validation_alias="Ev_ID")
    parent_ids: list[str] = Field(default=[], validation_alias="Parent")
    document_ids: list[str] = Field(validation_alias="Document_ID")
    name: str = Field(validation_alias="Name")
    description: str = Field(default="", validation_alias="Description")
    description_page: int | None = Field(
        default=None, validation_alias="Description_page"
    )
    additional_evidence: str = Field(default="", validation_alias="Additional evidence")
    entity_ids: list[str] = Field(
        default=[], validation_alias="CausalTax_Entity (Synced)"
    )
    intent_ids: list[str] = Field(
        default=[], validation_alias="CausalTax_Intent (Synced)"
    )
    timing_ids: list[str] = Field(
        default=[], validation_alias="CausalTax_Timing (Synced)"
    )
    domain_ids: list[str] = Field(
        default=[], validation_alias="Domain Category (Synced)"
    )
    subdomain_ids: list[str] = Field(
        default=[], validation_alias="Subdomain Category (Synced)"
    )


class TaxonomyNames(BaseModel, frozen=True):
    """Taxonomy values by record ID: causal values by name, domains by code."""

    causal: dict[str, str]
    domains: dict[str, str]


async def fetch_documents(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[ExportDocument]:
    table = Table(client, base_id=base_id, table_name=table_name)
    documents = [
        ExportDocument.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate(fields=_aliases(ExportDocument))
    ]
    logger.info(f"Read {len(documents)} documents")
    return documents


async def fetch_risks(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[ExportRisk]:
    table = Table(client, base_id=base_id, table_name=table_name)
    risks = [
        ExportRisk.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate(fields=_aliases(ExportRisk))
    ]
    logger.info(f"Read {len(risks)} risks")
    return risks


async def fetch_taxonomy_names(
    client: AirtableClient,
    *,
    base_id: str,
    causal_table: str,
    domain_table: str,
) -> TaxonomyNames:
    causal = Table(client, base_id=base_id, table_name=causal_table)
    domains = Table(client, base_id=base_id, table_name=domain_table)
    causal_entries = [
        CausalEntry.model_validate({"record_id": record.id, **record.fields})
        async for record in causal.iterate(fields=_aliases(CausalEntry))
    ]
    domain_entries = [
        DomainEntry.model_validate({"record_id": record.id, **record.fields})
        async for record in domains.iterate(fields=_aliases(DomainEntry))
    ]
    return TaxonomyNames(
        causal={entry.record_id: entry.name.strip() for entry in causal_entries},
        domains={entry.record_id: entry.code.strip() for entry in domain_entries},
    )


def _aliases(model: type[BaseModel]) -> list[str]:
    return [
        field.validation_alias
        for field in model.model_fields.values()
        if isinstance(field.validation_alias, str)
    ]
