from risk_repository.classify import Evidence, RiskContent, codable_risks
from risk_repository.evaluate.classify import ground_truth_nodes
from risk_repository.evaluate.ground_truth import GroundTruthContent, GroundTruthRisk
from risk_repository.merge.evidence import EvidenceItem


def group(ev_id: str, name: str) -> GroundTruthContent:
    return GroundTruthContent(
        ev_id=ev_id,
        name=name,
        description="",
        quote=None,
        additional_evidence=(),
        page=None,
    )


def risk(ev_id: str, name: str) -> GroundTruthRisk:
    return GroundTruthRisk(
        ev_id=ev_id,
        name=name,
        description="Models produce slurs.",
        quote="They produce slurs.",
        additional_evidence=(EvidenceItem(text="", page=3, quote="Slurs appeared."),),
        page=2,
        document_readable_id="Doe2025",
        ancestors=(group("01.01.00", "Harms"), group("01.01.01", "Toxicity")),
        is_leaf=True,
        entity="AI",
        intent=None,
        timing=None,
        subdomain_code="1.2",
    )


SLURS = risk("01.01.01.01", "Slurs")


class TestGroundTruthNodes:
    def test_chains_a_risk_below_its_groups(self) -> None:
        nodes = ground_truth_nodes(SLURS)

        assert [(node.node_id, node.parent_id) for node in nodes] == [
            ("01.01.00", None),
            ("01.01.01", "01.01.00"),
            ("01.01.01.01", "01.01.01"),
        ]

    def test_carries_the_risk_content(self) -> None:
        *_, node = ground_truth_nodes(SLURS)

        assert node.content == RiskContent(
            name="Slurs",
            description="Models produce slurs.",
            supporting_quote="They produce slurs.",
            additional_evidence=(Evidence(text="", quote="Slurs appeared."),),
        )

    def test_codes_only_the_risk_with_its_groups_as_context(self) -> None:
        [coded] = codable_risks(ground_truth_nodes(SLURS))

        assert coded.risk_id == "01.01.01.01"
        assert [ancestor.name for ancestor in coded.ancestors] == ["Harms", "Toxicity"]

    def test_codes_each_sibling_once_beneath_shared_groups(self) -> None:
        siblings = (SLURS, risk("01.01.01.02", "Threats"))

        coded = codable_risks(
            node for sibling in siblings for node in ground_truth_nodes(sibling)
        )

        assert [risk.risk_id for risk in coded] == ["01.01.01.01", "01.01.01.02"]
