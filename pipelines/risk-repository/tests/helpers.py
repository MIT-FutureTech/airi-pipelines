from risk_repository.extract import ExtractedRisk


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
