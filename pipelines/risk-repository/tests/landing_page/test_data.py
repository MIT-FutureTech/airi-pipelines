from datetime import date

import pytest

from risk_repository.export.entries import Entry, EntryType
from risk_repository.landing_page.data import PageData, build_page_data
from risk_repository.landing_page.documents import DocumentDetails
from risk_repository.landing_page.taxonomy import CausalTerm, DomainTerm

CAUSAL_TERMS = [
    CausalTerm(name="Entity", children="Human, AI, Other"),
    CausalTerm(name="AI", axis="Entity", description="Due to an AI system"),
    CausalTerm(name="Other", axis="Entity", description="Ambiguous"),
    CausalTerm(name="Human", axis="Entity", description="Due to humans\n"),
    CausalTerm(name="Intent", children="Intentional, Other"),
    CausalTerm(name="Intentional", axis="Intent", description="On purpose"),
    CausalTerm(name="Other", axis="Intent", description="Unclear"),
    CausalTerm(name="Timing", children="Pre-deployment"),
    CausalTerm(name="Pre-deployment", axis="Timing", description="Before release"),
    CausalTerm(name="Not coded", description="Not coded against the causal taxonomy"),
]
DOMAIN_TERMS = [
    DomainTerm(code="2", name="Privacy & Security"),
    DomainTerm(code="1.X", name="Discrimination not elsewhere classified"),
    DomainTerm(code="1", name="Discrimination & Toxicity"),
    DomainTerm(code="1.2", name="Exposure to toxic content", description="Toxic"),
    DomainTerm(code="2.1", name="Compromise of privacy", description="Leaks"),
    DomainTerm(code="1.1", name="Unfair discrimination", description="Unequal"),
    DomainTerm(code="X", name="Domain not coded"),
    DomainTerm(code="X.1", name="Subdomain not coded"),
]
DOCUMENT = {"document_title": "A Survey", "document_ref": "Doe2025", "document_id": 7}
DOCUMENT_DETAILS = [
    DocumentDetails(
        paper_id=7,
        authors="Doe & Roe",
        published=date(2025, 3, 1),
        url="https://example.org/survey",
    )
]


def entry(entry_id: str, entry_type: EntryType, **fields: str | bool | None) -> Entry:
    return Entry.model_validate(
        {
            "entry_id": entry_id,
            "entry_type": entry_type,
            "is_leaf": entry_type == EntryType.RISK,
            "is_risk": entry_type == EntryType.RISK,
            **DOCUMENT,
            **fields,
        }
    )


def build(
    *entries: Entry,
    document_details: list[DocumentDetails] = DOCUMENT_DETAILS,
    causal_terms: list[CausalTerm] = CAUSAL_TERMS,
) -> PageData:
    return build_page_data(
        entries,
        document_details=document_details,
        causal_terms=causal_terms,
        domain_terms=DOMAIN_TERMS,
    )


class TestEntries:
    def test_lists_each_document_once(self) -> None:
        data = build(
            entry("07.00.00", EntryType.DOCUMENT),
            entry("07.01.00", EntryType.RISK, name="Harm"),
        )

        assert [(d.id, d.ref, d.title) for d in data.documents] == [
            (7, "Doe2025", "A Survey")
        ]

    def test_cites_each_document(self) -> None:
        [document] = build(entry("07.00.00", EntryType.DOCUMENT)).documents

        assert (document.authors, document.year, document.url) == (
            "Doe & Roe",
            2025,
            "https://example.org/survey",
        )

    def test_rejects_a_document_without_citation_details(self) -> None:
        with pytest.raises(ValueError, match="Doe2025 has no citation details"):
            build(entry("07.00.00", EntryType.DOCUMENT), document_details=[])

    def test_keeps_groups_and_risks_in_order(self) -> None:
        data = build(
            entry("07.01.00", EntryType.GROUP, name="Harms"),
            entry("07.01.01", EntryType.RISK, name="Harm", parent_entry_id="07.01.00"),
            entry("07.01.01.e1", EntryType.EVIDENCE, parent_entry_id="07.01.01"),
        )

        assert [(e.id, e.parent_id, e.is_risk) for e in data.entries] == [
            ("07.01.00", None, False),
            ("07.01.01", "07.01.00", True),
        ]

    def test_carries_the_coding(self) -> None:
        [risk] = build(
            entry(
                "07.01.00",
                EntryType.RISK,
                name="Harm",
                causal_entity="AI",
                causal_intent="Intentional",
                causal_timing="Pre-deployment",
                domain_code="1",
                subdomain_code="1.2",
            )
        ).entries

        assert (
            risk.entity,
            risk.intent,
            risk.timing,
            risk.domain_code,
            risk.subdomain_code,
        ) == ("AI", "Intentional", "Pre-deployment", "1", "1.2")

    def test_reads_not_coded_values_as_empty(self) -> None:
        [risk] = build(
            entry(
                "07.01.00",
                EntryType.RISK,
                name="Harm",
                causal_entity="Not coded",
                domain_code="X",
                subdomain_code="X.1",
            )
        ).entries

        assert (risk.entity, risk.domain_code, risk.subdomain_code) == (
            None,
            None,
            None,
        )

    def test_rejects_a_risk_without_a_name(self) -> None:
        with pytest.raises(ValueError, match="has no name"):
            build(entry("07.01.00", EntryType.RISK))


class TestCausalTaxonomy:
    def test_orders_the_axes_and_their_values(self) -> None:
        data = build()

        assert [
            (axis.name, [value.name for value in axis.values])
            for axis in data.causal_taxonomy
        ] == [
            ("Entity", ["Human", "AI", "Other"]),
            ("Intent", ["Intentional", "Other"]),
            ("Timing", ["Pre-deployment"]),
        ]

    def test_trims_descriptions(self) -> None:
        human = build().causal_taxonomy[0].values[0]

        assert human.description == "Due to humans"

    def test_rejects_an_axis_whose_values_disagree_with_its_list(self) -> None:
        terms = [
            CausalTerm(name="Entity", children="Human, AI")
            if term.name == "Entity"
            else term
            for term in CAUSAL_TERMS
        ]

        with pytest.raises(ValueError, match="Entity lists"):
            build(causal_terms=terms)


class TestDomainTaxonomy:
    def test_nests_subdomains_in_order_and_leaves_out_not_coded(self) -> None:
        data = build()

        assert [
            (domain.code, [subdomain.code for subdomain in domain.subdomains])
            for domain in data.domain_taxonomy
        ] == [("1", ["1.1", "1.2", "1.X"]), ("2", ["2.1"])]

    def test_keeps_subdomain_descriptions(self) -> None:
        subdomain = build().domain_taxonomy[1].subdomains[0]

        assert (subdomain.name, subdomain.description) == (
            "Compromise of privacy",
            "Leaks",
        )
