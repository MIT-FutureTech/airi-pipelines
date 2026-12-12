import logging

from pydantic import BaseModel, Field

from risk_repository.classify_pending.reviews import ReviewField
from risk_repository.merge.codings import Review, ReviewMode
from toolbox.airtable import AirtableClient, Table

logger = logging.getLogger(__name__)


class RiskRecord(BaseModel, frozen=True, validate_by_name=True):
    """A risk or group extracted from one of the new papers."""

    record_id: str
    readable_id: str = Field(validation_alias="ReadableId")
    quick_ref: str = Field(validation_alias="QuickRef")
    name: str = Field(validation_alias="Name")
    parent_ids: list[str] = Field(default=[], validation_alias="Parent")
    description: str = Field(default="", validation_alias="Description")
    description_page: int | None = Field(
        default=None, validation_alias="DescriptionPage"
    )
    supporting_quote: str = Field(default="", validation_alias="SupportingQuote")
    additional_evidence: str | None = Field(
        default=None, validation_alias="AdditionalEvidence"
    )
    extraction_reviewer: str | None = Field(default=None, validation_alias="Reviewer")
    origin: str = Field(validation_alias="Origin")


class _ReviewRecord(BaseModel, frozen=True):
    risk_ids: list[str] = Field(validation_alias="Risk")
    reviewer: str = Field(validation_alias="Reviewer")
    field: ReviewField = Field(validation_alias="Field")
    value: str = Field(validation_alias="Value")
    mode: ReviewMode = Field(validation_alias="Mode")


class ScreenedPaper(BaseModel, frozen=True, validate_by_name=True):
    """A paper that passed full-text screening, with its bibliographic details."""

    record_id: str
    title: str = Field(validation_alias="title")
    authors: str = Field(validation_alias="authors")
    year: int = Field(validation_alias="year")
    doi: str | None = Field(default=None, validation_alias="doi")
    url: str | None = Field(default=None, validation_alias="url")
    document_type: str = Field(validation_alias="document_type")
    first_review_status: str | None = Field(
        default=None, validation_alias="review_status_1"
    )
    second_decision: str | None = Field(
        default=None, validation_alias="human_include_2"
    )


class ExtractionRecord(BaseModel, frozen=True, validate_by_name=True):
    """The record that assigns a screened paper its QuickRef."""

    quick_ref: str = Field(validation_alias="QuickRef")
    screening_ids: list[str] = Field(default=[], validation_alias="Full-Text Screening")


class ProductionDocument(BaseModel, frozen=True, validate_by_name=True):
    record_id: str
    quick_ref: str = Field(validation_alias="QuickRef")
    paper_id: int = Field(validation_alias="PaperID")
    title: str = Field(validation_alias="DocTitle")


class StaffMember(BaseModel, frozen=True, validate_by_name=True):
    record_id: str
    name: str = Field(validation_alias="Name")


async def fetch_risks(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[RiskRecord]:
    table = Table(client, base_id=base_id, table_name=table_name)
    risks = [
        RiskRecord.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate(fields=_aliases(RiskRecord))
    ]
    logger.info(f"Read {len(risks)} risks")
    return risks


async def fetch_reviews(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[Review]:
    table = Table(client, base_id=base_id, table_name=table_name)
    reviews: list[Review] = []
    async for record in table.iterate(fields=_aliases(_ReviewRecord)):
        row = _ReviewRecord.model_validate(record.fields)
        if len(row.risk_ids) != 1:
            raise ValueError(
                f"Review {record.id} links to {len(row.risk_ids)} risks, not 1"
            )
        reviews.append(
            Review(
                risk_id=row.risk_ids[0],
                reviewer=row.reviewer,
                field=row.field,
                value=row.value,
                mode=row.mode,
            )
        )
    logger.info(f"Read {len(reviews)} classification reviews")
    return reviews


async def fetch_screened_papers(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
    view: str,
) -> list[ScreenedPaper]:
    table = Table(client, base_id=base_id, table_name=table_name)
    papers = [
        ScreenedPaper.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate(fields=_aliases(ScreenedPaper), view=view)
    ]
    logger.info(f"Read {len(papers)} screened papers")
    return papers


async def fetch_extractions(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[ExtractionRecord]:
    table = Table(client, base_id=base_id, table_name=table_name)
    return [
        ExtractionRecord.model_validate(record.fields)
        async for record in table.iterate(fields=_aliases(ExtractionRecord))
    ]


async def fetch_production_documents(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[ProductionDocument]:
    table = Table(client, base_id=base_id, table_name=table_name)
    return [
        ProductionDocument.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate(fields=_aliases(ProductionDocument))
    ]


async def fetch_staff(
    client: AirtableClient,
    *,
    base_id: str,
    table_name: str,
) -> list[StaffMember]:
    table = Table(client, base_id=base_id, table_name=table_name)
    return [
        StaffMember.model_validate({"record_id": record.id, **record.fields})
        async for record in table.iterate(fields=_aliases(StaffMember))
    ]


def _aliases(model: type[BaseModel]) -> list[str]:
    return [
        field.validation_alias
        for field in model.model_fields.values()
        if isinstance(field.validation_alias, str)
    ]
