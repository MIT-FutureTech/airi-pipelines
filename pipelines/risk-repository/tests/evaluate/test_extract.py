from risk_repository.evaluate.extract import evaluate_extraction
from risk_repository.evaluate.ground_truth import GroundTruthRisk
from risk_repository.evaluate.match import DocumentMatchResult
from risk_repository.extract import ExtractedRisk

TOXICITY = GroundTruthRisk(
    ev_id="01.01.00",
    name="Toxicity",
    description="",
    quote=None,
    additional_evidence=(),
    page=None,
    document_readable_id="Doe2025",
    ancestors=(),
    is_leaf=True,
    is_risk=True,
    entity=None,
    intent=None,
    timing=None,
    subdomain_code=None,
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


class TestEvaluateExtraction:
    def test_counts_extracted_risks_below_the_top_level_as_subcategories(
        self,
    ) -> None:
        document = DocumentMatchResult(
            readable_id="Doe2025",
            gt_risks=[TOXICITY],
            pipeline_risks=[
                extracted("Harms", parent=None),
                extracted("Toxicity", parent="Harms"),
                extracted("Slurs", parent="Toxicity"),
            ],
            matches=[],
        )

        metrics = evaluate_extraction([document])

        assert metrics.pipeline.category.total == 1
        assert metrics.pipeline.subcategory.total == 2
