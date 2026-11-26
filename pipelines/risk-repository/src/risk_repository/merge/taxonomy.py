from collections.abc import Iterable

from pydantic import BaseModel, Field

from risk_repository.classify import Entity, Intent, Subdomain, Timing
from risk_repository.merge.codings import Coding
from toolbox.airtable import AirtableClient, Table

ENTITY_AXIS = "Entity"
INTENT_AXIS = "Intent"
TIMING_AXIS = "Timing"


class CausalEntry(BaseModel, frozen=True, validate_by_name=True):
    """A value on one axis of the causal taxonomy, such as Intent > Other."""

    record_id: str
    name: str = Field(validation_alias="Name")
    axis: str | None = Field(default=None, validation_alias="Parent")


class DomainEntry(BaseModel, frozen=True, validate_by_name=True):
    """A domain or subdomain of the domain taxonomy, identified by its code."""

    record_id: str
    code: str = Field(validation_alias="Code")


class TaxonomyLinks(BaseModel, frozen=True):
    """The taxonomy records a coded risk links to."""

    entity: str
    intent: str
    timing: str
    domain: str
    subdomain: str


class Taxonomy(BaseModel, frozen=True):
    """Taxonomy record IDs, keyed by axis and value for causes and by code for domains.

    Causal values are matched within their axis because the same name, such as
    "Other", appears on every axis.
    """

    causal: dict[tuple[str, str], str]
    domains: dict[str, str]

    def links(self, coding: Coding) -> TaxonomyLinks:
        return TaxonomyLinks(
            entity=self.causal[(ENTITY_AXIS, coding.entity)],
            intent=self.causal[(INTENT_AXIS, coding.intent)],
            timing=self.causal[(TIMING_AXIS, coding.timing)],
            domain=self.domains[coding.domain],
            subdomain=self.domains[coding.subdomain],
        )


def build_taxonomy(
    causal: Iterable[CausalEntry],
    domains: Iterable[DomainEntry],
) -> Taxonomy:
    """Index the taxonomy records, checking every possible coding resolves to one."""
    causal_ids: dict[tuple[str, str], str] = {}
    for entry in causal:
        if entry.axis is None:
            continue
        key = (entry.axis, entry.name.strip().lower())
        if key in causal_ids:
            raise ValueError(f"Two causal taxonomy records for {key}")
        causal_ids[key] = entry.record_id

    domain_ids: dict[str, str] = {}
    for entry in domains:
        code = entry.code.strip()
        if code in domain_ids:
            raise ValueError(f"Two domain taxonomy records for {code!r}")
        domain_ids[code] = entry.record_id

    expected_causal = [
        *((ENTITY_AXIS, value) for value in Entity),
        *((INTENT_AXIS, value) for value in Intent),
        *((TIMING_AXIS, value) for value in Timing),
    ]
    expected_domains = {
        code for subdomain in Subdomain for code in (subdomain, subdomain.split(".")[0])
    }
    missing = [
        *(
            f"{axis} {value}"
            for axis, value in expected_causal
            if (axis, value) not in causal_ids
        ),
        *sorted(code for code in expected_domains if code not in domain_ids),
    ]
    if missing:
        raise ValueError(f"No taxonomy record for: {', '.join(missing)}")
    return Taxonomy(causal=causal_ids, domains=domain_ids)


async def fetch_taxonomy(
    client: AirtableClient,
    *,
    base_id: str,
    causal_table: str,
    domain_table: str,
) -> Taxonomy:
    causal = Table(client, base_id=base_id, table_name=causal_table)
    domains = Table(client, base_id=base_id, table_name=domain_table)
    return build_taxonomy(
        [
            CausalEntry.model_validate({"record_id": record.id, **record.fields})
            async for record in causal.iterate(fields=["Name", "Parent"])
        ],
        [
            DomainEntry.model_validate({"record_id": record.id, **record.fields})
            async for record in domains.iterate(fields=["Code"])
        ],
    )
