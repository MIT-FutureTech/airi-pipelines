import pytest

from risk_repository.classify import Entity, Intent, Subdomain, Timing
from risk_repository.merge.codings import Coding
from risk_repository.merge.taxonomy import (
    CausalEntry,
    DomainEntry,
    TaxonomyLinks,
    build_taxonomy,
)

AXES = {
    "Entity": ["Human", "AI", "Other"],
    "Intent": ["Intentional", "Unintentional", "Other"],
    "Timing": ["Pre-deployment", "Post-deployment", "Other"],
}


def causal_entries() -> list[CausalEntry]:
    entries = [CausalEntry(record_id="recNotCoded", name="Not coded", axis=None)]
    for axis, names in AXES.items():
        entries.append(CausalEntry(record_id=f"rec{axis}", name=axis, axis=None))
        entries += [
            CausalEntry(record_id=f"rec{axis}{name}", name=name, axis=axis)
            for name in names
        ]
    return entries


def domain_entries() -> list[DomainEntry]:
    codes = {code for s in Subdomain for code in (s.value, s.split(".")[0])}
    return [DomainEntry(record_id=f"rec{code}", code=f"{code}\n") for code in codes]


class TestBuildTaxonomy:
    def test_resolves_a_coding_within_each_axis(self) -> None:
        taxonomy = build_taxonomy(causal_entries(), domain_entries())

        links = taxonomy.links(
            Coding(
                entity=Entity.AI,
                intent=Intent.OTHER,
                timing=Timing.OTHER,
                subdomain=Subdomain.LACK_OF_ROBUSTNESS,
            )
        )

        assert links == TaxonomyLinks(
            entity="recEntityAI",
            intent="recIntentOther",
            timing="recTimingOther",
            domain="rec7",
            subdomain="rec7.3",
        )

    def test_links_unclassified_to_the_uncoded_domain(self) -> None:
        taxonomy = build_taxonomy(causal_entries(), domain_entries())

        links = taxonomy.links(
            Coding(
                entity=Entity.HUMAN,
                intent=Intent.INTENTIONAL,
                timing=Timing.PRE_DEPLOYMENT,
                subdomain=Subdomain.UNCLASSIFIED,
            )
        )

        assert (links.domain, links.subdomain) == ("recX", "recX.1")

    def test_rejects_a_missing_value(self) -> None:
        causal = [entry for entry in causal_entries() if entry.name != "Unintentional"]

        with pytest.raises(ValueError, match="Intent unintentional"):
            build_taxonomy(causal, domain_entries())

    def test_rejects_a_missing_code(self) -> None:
        domains = [entry for entry in domain_entries() if entry.code.strip() != "6.4"]

        with pytest.raises(ValueError, match=r"6\.4"):
            build_taxonomy(causal_entries(), domains)

    def test_rejects_a_duplicate_value(self) -> None:
        causal = [
            *causal_entries(),
            CausalEntry(record_id="recDuplicate", name="ai", axis="Entity"),
        ]

        with pytest.raises(ValueError, match="Two causal"):
            build_taxonomy(causal, domain_entries())
