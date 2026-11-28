import json
import random
from pathlib import Path

import pytest

from risk_repository.export.entries import (
    Entry,
    EntryType,
    build_entries,
    write_entries,
)
from risk_repository.export.sources import ExportDocument, ExportRisk, TaxonomyNames

FIXTURE = Path(__file__).parent / "data" / "risks-v5.csv"

TAXONOMY = TaxonomyNames(
    causal={
        "recHuman": "Human",
        "recAI": "AI",
        "recEntityOther": "Other",
        "recIntentional": "Intentional",
        "recUnintentional": "Unintentional",
        "recIntentOther": "Other",
        "recPre": "Pre-deployment",
        "recPost": "Post-deployment",
    },
    domains={
        "rec1": "1",
        "rec1.1": "1.1",
        "rec4": "4",
        "rec4.2": "4.2",
        "rec6": "6",
        "rec6.5": "6.5",
        "rec6.X": "6.X",
        "rec7": "7",
        "rec7.4": "7.4",
        "recX": "X",
        "recX.1": "X.1",
    },
)
DEEP = ExportDocument(
    record_id="recDeep",
    quick_ref="Nakamura2026",
    paper_id=80,
    title="Deep Taxonomy of Frontier Model Risks",
)
TWO_LEVEL = ExportDocument(
    record_id="recTwoLevel",
    quick_ref="Okonkwo2026",
    paper_id=81,
    title="A Two-Level Survey of Deployment Risks",
)


def risk(
    ev_id: str,
    name: str,
    *,
    parent: str | None = None,
    document: ExportDocument = DEEP,
    description: str = "",
    page: int | None = None,
    evidence: list[dict[str, object]] | None = None,
    coding: tuple[str | None, ...] = (),
) -> ExportRisk:
    entity, intent, timing, domain, subdomain = coding or (None,) * 5
    return ExportRisk(
        record_id=f"rec{ev_id}",
        ev_id=ev_id,
        parent_ids=[f"rec{parent}"] if parent else [],
        document_ids=[document.record_id],
        name=name,
        description=description,
        description_page=page,
        additional_evidence=json.dumps(evidence) if evidence else "",
        entity_ids=[entity] if entity else [],
        intent_ids=[intent] if intent else [],
        timing_ids=[timing] if timing else [],
        domain_ids=[domain] if domain else [],
        subdomain_ids=[subdomain] if subdomain else [],
    )


FIXTURE_RISKS = [
    risk(
        "80.01.00",
        "Governance and oversight",
        description="Risks arising from the institutions and processes that are "
        + "meant to constrain frontier model development, rather than from the "
        + "models themselves.",
        page=4,
    ),
    risk(
        "80.01.01",
        "Regulatory capture",
        parent="80.01.00",
        description="Developers shape the rules they are subject to, so oversight "
        + "bodies adopt the safety framing of the firms they supervise.",
        page=5,
        coding=("recHuman", "recIntentional", "recPost", "rec6", "rec6.5"),
    ),
    risk(
        "80.01.02",
        "Oversight gaps",
        parent="80.01.00",
        description="Points at which no party is accountable for a model's "
        + "behaviour.",
        page=6,
    ),
    risk(
        "80.01.02.01",
        "Cross-border gaps",
        parent="80.01.02",
        coding=("recHuman", "recIntentOther", "recPost", "rec6", "rec6.5"),
    ),
    risk("80.01.02.02", "Audit", parent="80.01.02"),
    risk(
        "80.01.02.02.01",
        "Unauditable systems",
        parent="80.01.02.02",
        description="Auditors cannot obtain the access needed to verify a "
        + "developer's safety claims.",
        page=8,
        coding=("recAI", "recUnintentional", "recPre", "rec7", "rec7.4"),
    ),
    risk(
        "80.02.00",
        "Misuse",
        description="Harms that require a deliberate actor.",
        page=11,
    ),
    risk(
        "80.02.01",
        "Offensive cyber capability uplift",
        parent="80.02.00",
        description="Models lower the expertise needed to discover and exploit "
        + "software vulnerabilities at scale.",
        page=12,
        evidence=[
            {
                "text": "",
                "page": 13,
                "quote": "In our evaluation the model produced a working exploit "
                + "chain for two of the five unpatched targets.",
            },
            {
                "text": "Reported uplift was largest for participants with no prior "
                + "security training.",
                "page": 14,
                "quote": "",
            },
        ],
        coding=("recHuman", "recIntentional", "recPost", "rec4", "rec4.2"),
    ),
    risk(
        "80.02.02",
        "Erosion of attribution norms",
        parent="80.02.00",
        description="The paper treats the decay of shared expectations about "
        + "attributing online action as a risk, but it does not map onto the "
        + "domain taxonomy.",
        page=15,
        coding=("recHuman", "recIntentOther", "recPost", "recX", "recX.1"),
    ),
    risk(
        "80.03.00",
        "Compute concentration",
        description="Access to frontier training compute is held by a small "
        + "number of firms.",
        page=17,
        coding=("recHuman", "recIntentOther", "recPost", "rec6", "rec6.X"),
    ),
    risk(
        "81.01.00",
        "Representational harms",
        document=TWO_LEVEL,
        description="Harms that follow from how groups of people are depicted.",
        page=2,
    ),
    risk(
        "81.01.01",
        "Stereotyped depiction",
        parent="81.01.00",
        document=TWO_LEVEL,
        description="Generated portrayals of occupations track the demographic "
        + "skew of the training corpus.",
        page=3,
        evidence=[
            {
                "text": "",
                "page": 4,
                "quote": "Across 400 prompts, 86% of generated images for "
                + "'surgeon' depicted men.",
            }
        ],
        coding=("recAI", "recUnintentional", "recPost", "rec1", "rec1.1"),
    ),
    risk(
        "81.02.00",
        "Unreviewed deployment",
        document=TWO_LEVEL,
        description="Listed by the authors but not yet classified.",
        page=6,
    ),
]


def entries_by_id(entries: list[Entry]) -> dict[str, Entry]:
    return {entry.entry_id: entry for entry in entries}


class TestBuildEntries:
    def test_reproduces_the_navigator_fixture(self, tmp_path: Path) -> None:
        shuffled = random.Random(0).sample(FIXTURE_RISKS, len(FIXTURE_RISKS))
        output = tmp_path / "risks.csv"

        write_entries(build_entries([TWO_LEVEL, DEEP], shuffled, TAXONOMY), output)

        assert output.read_text() == FIXTURE.read_text()

    def test_publishes_the_codings_of_a_coded_group(self) -> None:
        group = risk(
            "80.01.00",
            "Group",
            coding=("recHuman", "recIntentional", "recPost", "rec6", "rec6.5"),
        )
        leaf = risk("80.01.01", "Leaf", parent="80.01.00")

        entries = entries_by_id(build_entries([DEEP], [group, leaf], TAXONOMY))

        assert entries["80.01.00"].entry_type == EntryType.GROUP
        assert entries["80.01.00"].subdomain == "6.5 > Governance failure"
        assert not entries["80.01.00"].is_risk

    def test_publishes_an_excluded_risk_with_a_domain_as_that_domain(self) -> None:
        excluded = risk(
            "80.01.00",
            "Excluded",
            coding=("recHuman", "recIntentional", "recPost", "rec4", "recX.1"),
        )

        [_, entry] = build_entries([DEEP], [excluded], TAXONOMY)

        assert entry.domain == "4. Malicious Actors & Misuse"
        assert entry.subdomain == "4.0 > Malicious use"

    def test_counts_a_partly_coded_leaf_as_a_risk(self) -> None:
        partial = risk(
            "80.01.00", "Partial", coding=("recHuman", None, None, None, "recX.1")
        )

        [_, entry] = build_entries([DEEP], [partial], TAXONOMY)

        assert entry.is_risk
        assert entry.causal_intent is None

    def test_rejects_a_duplicated_ev_id(self) -> None:
        with pytest.raises(ValueError, match="used by more than one row"):
            build_entries(
                [DEEP], [risk("80.01.00", "One"), risk("80.01.00", "Two")], TAXONOMY
            )

    def test_rejects_an_ev_id_from_another_paper(self) -> None:
        with pytest.raises(ValueError, match="PaperID 80"):
            build_entries([DEEP], [risk("81.01.00", "Misfiled")], TAXONOMY)

    def test_rejects_a_malformed_ev_id(self) -> None:
        with pytest.raises(ValueError, match="Malformed"):
            build_entries([DEEP], [risk("80.01.01.a", "Malformed")], TAXONOMY)

    def test_rejects_two_links_on_one_axis(self) -> None:
        doubled = risk("80.01.00", "Doubled").model_copy(
            update={"entity_ids": ["recHuman", "recAI"]}
        )

        with pytest.raises(ValueError, match="more than one Entity"):
            build_entries([DEEP], [doubled], TAXONOMY)

    def test_rejects_evidence_that_is_not_a_list_of_items(self) -> None:
        legacy = risk("80.01.00", "Legacy").model_copy(
            update={"additional_evidence": '["A bare quote."]'}
        )

        with pytest.raises(ValueError, match="validation error"):
            build_entries([DEEP], [legacy], TAXONOMY)
