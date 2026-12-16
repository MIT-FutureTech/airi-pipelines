from pydantic import BaseModel, Field

from toolbox.airtable import AirtableClient, Table


class CausalTerm(
    BaseModel, frozen=True, validate_by_name=True, str_strip_whitespace=True
):
    """A row of the causal taxonomy: an axis such as Intent, or a value on one.

    An axis lists its values in `children`, separated by commas.
    """

    name: str = Field(validation_alias="Name")
    axis: str | None = Field(default=None, validation_alias="Parent")
    description: str = Field(default="", validation_alias="Description")
    children: str = Field(default="", validation_alias="Children")


class DomainTerm(
    BaseModel, frozen=True, validate_by_name=True, str_strip_whitespace=True
):
    """A row of the domain taxonomy: a domain such as 6, or a subdomain such as 6.5."""

    code: str = Field(validation_alias="Code")
    name: str = Field(validation_alias="Name")
    description: str = Field(default="", validation_alias="Description")


async def fetch_causal_terms(
    client: AirtableClient, *, base_id: str, table_name: str
) -> list[CausalTerm]:
    table = Table(client, base_id=base_id, table_name=table_name)
    return [
        CausalTerm.model_validate(record.fields)
        async for record in table.iterate(fields=_aliases(CausalTerm))
    ]


async def fetch_domain_terms(
    client: AirtableClient, *, base_id: str, table_name: str
) -> list[DomainTerm]:
    table = Table(client, base_id=base_id, table_name=table_name)
    return [
        DomainTerm.model_validate(record.fields)
        async for record in table.iterate(fields=_aliases(DomainTerm))
    ]


def _aliases(model: type[BaseModel]) -> list[str]:
    return [
        field.validation_alias
        for field in model.model_fields.values()
        if isinstance(field.validation_alias, str)
    ]
