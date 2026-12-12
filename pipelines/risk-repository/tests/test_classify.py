from risk_repository.classify import (
    Evidence,
    RiskContent,
    codable_risks,
    extracted_risk_nodes,
)
from risk_repository.extract import AdditionalInfo, ExtractedRisk, ExtractionResult

from .helpers import extracted

EXTRACTION = ExtractionResult(
    risks=[
        extracted("Harms", parent=None),
        extracted("Slurs", parent="Toxicity"),
        extracted("Toxicity", parent="Harms"),
    ],
    dimensions=[],
)


class TestExtractedRiskNodes:
    def test_links_each_node_to_its_parent(self) -> None:
        nodes = extracted_risk_nodes(EXTRACTION, readable_id="Doe2025")

        assert [(node.node_id, node.parent_id) for node in nodes] == [
            ("Doe2025-000", None),
            ("Doe2025-001", "Doe2025-002"),
            ("Doe2025-002", "Doe2025-000"),
        ]

    def test_carries_the_risk_content(self) -> None:
        risk = ExtractedRisk(
            name="Slurs",
            definition="Models produce slurs.",
            additional_info=[AdditionalInfo(text="", page=2, quote="Slurs appeared.")],
            parent=None,
            page=1,
            quote="They produce slurs.",
            axis_links=[],
        )
        extraction = ExtractionResult(risks=[risk], dimensions=[])

        [node] = extracted_risk_nodes(extraction, readable_id="Doe2025")

        assert node.content == RiskContent(
            name="Slurs",
            description="Models produce slurs.",
            supporting_quote="They produce slurs.",
            additional_evidence=(Evidence(text="", quote="Slurs appeared."),),
        )

    def test_codes_only_leaves_with_their_groups_as_context(self) -> None:
        nodes = extracted_risk_nodes(EXTRACTION, readable_id="Doe2025")

        [coded] = codable_risks(nodes)

        assert coded.risk_id == "Doe2025-001"
        assert [ancestor.name for ancestor in coded.ancestors] == ["Harms", "Toxicity"]
