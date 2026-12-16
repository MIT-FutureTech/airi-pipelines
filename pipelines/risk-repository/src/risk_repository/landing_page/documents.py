from datetime import date

from pydantic import BaseModel, Field

from toolbox.airtable import AirtableClient, Table


class DocumentDetails(
    BaseModel, frozen=True, validate_by_name=True, str_strip_whitespace=True
):
    """What the landing page needs to cite a row of the Documents table."""

    paper_id: int = Field(validation_alias="PaperID")
    authors: str = Field(validation_alias="DocAuthors_Short")
    published: date = Field(validation_alias="PublishedDate")
    url: str | None = Field(default=None, validation_alias="URL")


async def fetch_document_details(
    client: AirtableClient, *, base_id: str, table_name: str
) -> list[DocumentDetails]:
    table = Table(client, base_id=base_id, table_name=table_name)
    fields = [
        field.validation_alias
        for field in DocumentDetails.model_fields.values()
        if isinstance(field.validation_alias, str)
    ]
    return [
        DocumentDetails.model_validate(record.fields)
        async for record in table.iterate(fields=fields)
    ]
