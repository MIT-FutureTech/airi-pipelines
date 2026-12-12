import logging
from pathlib import Path

import pytest

from risk_repository.classify import (
    CausalClassification,
    ClassificationResult,
    ClassifiedRisk,
    DomainClassification,
    Entity,
    Evidence,
    Intent,
    RiskContent,
    Subdomain,
    Timing,
    codable_risks,
)
from risk_repository.evaluate.classify import (
    evaluate_classification,
    ground_truth_nodes,
)
from risk_repository.evaluate.ground_truth import GroundTruthContent, GroundTruthRisk
from risk_repository.evaluate.match import DocumentMatchResult, MatchPair
from risk_repository.extract import ExtractedRisk
from risk_repository.merge.evidence import EvidenceItem
from risk_repository.results import PipelineStage, result_path, save


def group(ev_id: str, name: str) -> GroundTruthContent:
    return GroundTruthContent(
        ev_id=ev_id,
        name=name,
        description="",
        quote=None,
        additional_evidence=(),
        page=None,
    )


def risk(ev_id: str, name: str, *, is_risk: bool = True) -> GroundTruthRisk:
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
        is_risk=is_risk,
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


def classified(risk_id: str) -> ClassifiedRisk:
    return ClassifiedRisk(
        risk_id=risk_id,
        causal=CausalClassification(
            reasoning="",
            entity=Entity.AI,
            intent=Intent.UNINTENTIONAL,
            timing=Timing.POST_DEPLOYMENT,
        ),
        domain=DomainClassification(reasoning="", subdomain=Subdomain.TOXIC_CONTENT),
    )


def extracted(name: str, *, parent: str | None) -> ExtractedRisk:
    return ExtractedRisk(
        name=name,
        definition="",
        additional_info=[],
        parent=parent,
        page=1,
        quote="",
        axis_links=[],
    )


EXTRACTED = extracted("Toxicity", parent=None)


class TestEvaluateClassification:
    def test_scores_only_matches_to_risks(self, tmp_path: Path) -> None:
        save(
            result_path(tmp_path, PipelineStage.CLASSIFY, "Doe2025"),
            ClassificationResult(
                risks=[classified("Doe2025-000"), classified("Doe2025-001")]
            ),
        )
        document = DocumentMatchResult(
            readable_id="Doe2025",
            gt_risks=[SLURS, risk("01.01.01.02", "Threats", is_risk=False)],
            pipeline_risks=[EXTRACTED, EXTRACTED],
            matches=[
                MatchPair(gt_index=0, pipeline_index=0, reasoning=""),
                MatchPair(gt_index=1, pipeline_index=1, reasoning=""),
            ],
        )

        metrics = evaluate_classification([document], tmp_path)

        assert metrics.matched_risks == 1

    def test_finds_each_classification_by_risk_id(self, tmp_path: Path) -> None:
        save(
            result_path(tmp_path, PipelineStage.CLASSIFY, "Doe2025"),
            ClassificationResult(risks=[classified("Doe2025-001")]),
        )
        document = DocumentMatchResult(
            readable_id="Doe2025",
            gt_risks=[SLURS],
            pipeline_risks=[EXTRACTED, EXTRACTED],
            matches=[MatchPair(gt_index=0, pipeline_index=1, reasoning="")],
        )

        metrics = evaluate_classification([document], tmp_path)

        assert metrics.matched_risks == 1

    def test_skips_matches_to_groups_of_extracted_risks(
        self, tmp_path: Path, caplog: pytest.LogCaptureFixture
    ) -> None:
        save(
            result_path(tmp_path, PipelineStage.CLASSIFY, "Doe2025"),
            ClassificationResult(risks=[classified("Doe2025-001")]),
        )
        document = DocumentMatchResult(
            readable_id="Doe2025",
            gt_risks=[SLURS],
            pipeline_risks=[
                extracted("Toxicity", parent=None),
                extracted("Slurs", parent="Toxicity"),
            ],
            matches=[
                MatchPair(gt_index=0, pipeline_index=0, reasoning=""),
                MatchPair(gt_index=0, pipeline_index=1, reasoning=""),
            ],
        )

        with caplog.at_level(logging.WARNING):
            metrics = evaluate_classification([document], tmp_path)

        assert metrics.matched_risks == 1
        assert not caplog.records
