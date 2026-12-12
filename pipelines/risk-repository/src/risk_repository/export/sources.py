import logging

from pydantic import BaseModel, Field

from risk_repository.merge.taxonomy import CausalEntry
from toolbox.airtable import AirtableClient, Table

logger = logging.getLogger(__name__)


class ExportDocument(BaseModel, frozen=True, validate_by_name=True):
    """A row of the production Documents table.

    `live` marks a document whose risks are part of the public dataset. Airtable
    leaves out a checkbox that is not ticked.
    """

    record_id: str
    quick_ref: str = Field(validation_alias="QuickRef")
    paper_id: int = Field(validation_alias="PaperID")
    title: str = Field(validation_alias="DocTitle")
    live: bool = Field(default=False, validation_alias="Live")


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


class TaxonomyTerm(
    BaseModel, frozen=True, validate_by_name=True, str_strip_whitespace=True
):
    """A domain or subdomain, such as 6.5 Governance failure."""

    record_id: str
    code: str = Field(validation_alias="Code")
    name: str = Field(validation_alias="Name")


class TaxonomyRecords(BaseModel, frozen=True):
    """The taxonomy records risks link to, by record ID."""

    causal: dict[str, CausalEntry]
    domains: dict[str, TaxonomyTerm]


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


async def fetch_taxonomy_records(
    client: AirtableClient,
    *,
    base_id: str,
    causal_table: str,
    domain_table: str,
) -> TaxonomyRecords:
    causal = Table(client, base_id=base_id, table_name=causal_table)
    domains = Table(client, base_id=base_id, table_name=domain_table)
    return TaxonomyRecords(
        causal={
            record.id: CausalEntry.model_validate(
                {"record_id": record.id, **record.fields}
            )
            async for record in causal.iterate(fields=_aliases(CausalEntry))
        },
        domains={
            record.id: TaxonomyTerm.model_validate(
                {"record_id": record.id, **record.fields}
            )
            async for record in domains.iterate(fields=_aliases(TaxonomyTerm))
        },
    )


def _aliases(model: type[BaseModel]) -> list[str]:
    return [
        field.validation_alias
        for field in model.model_fields.values()
        if isinstance(field.validation_alias, str)
    ]
