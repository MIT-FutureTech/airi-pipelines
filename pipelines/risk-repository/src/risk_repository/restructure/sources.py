import logging

from pydantic import BaseModel, Field

from toolbox.airtable import AirtableClient, Table

logger = logging.getLogger(__name__)

_PRODUCTION_RISK_FIELDS = [
    "Ev_ID",
    "Category level",
    "Risk category",
    "Risk Subcategory",
    "Additional evidence",
    "AdditionalEvidence_PageNum",
]


class ProductionRisk(BaseModel, frozen=True, validate_by_name=True):
    """An existing row of production's two-level AI Risk Database."""

    record_id: str
    ev_id: str = Field(validation_alias="Ev_ID")
    category_level: str = Field(validation_alias="Category level")
    risk_category: str = Field(default="", validation_alias="Risk category")
    risk_subcategory: str = Field(default="", validation_alias="Risk Subcategory")
    additional_evidence: str | None = Field(
        default=None, validation_alias="Additional evidence"
    )
    evidence_page: int | None = Field(
        default=None, validation_alias="AdditionalEvidence_PageNum"
    )


async def fetch_production_risks(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[ProductionRisk]:
    table = Table(client, base_id=base_id, table_name=table_name)
    risks = [
        ProductionRisk.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate(fields=_PRODUCTION_RISK_FIELDS)
    ]
    logger.info(f"Read {len(risks)} production risks")
    return risks
