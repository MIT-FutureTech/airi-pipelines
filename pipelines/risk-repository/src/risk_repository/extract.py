import logging
from collections.abc import Sequence

import httpx
from pydantic import BaseModel

from risk_repository.documents import get_pdf
from risk_repository.records import DocumentRecord
from risk_repository.results import (
    PipelineStage,
    invalidate_downstream,
    result_path,
    save,
)
from risk_repository.settings import RiskRepositorySettings
from toolbox.concurrency import ConcurrentMap
from toolbox.llm import LLMClient, Message, PdfFile
from toolbox.log import log_context
from toolbox.text_processing.pdf import downsample_images

logger = logging.getLogger(__name__)


class AdditionalInfo(BaseModel):
    text: str
    page: int
    quote: str


class AxisLink(BaseModel):
    dimension: str
    value: str


class ExtractedRisk(BaseModel):
    name: str
    definition: str
    additional_info: list[AdditionalInfo]
    parent: str | None
    page: int
    quote: str
    axis_links: list[AxisLink]


class DimensionValue(BaseModel):
    name: str
    definition: str
    page: int
    quote: str


class Dimension(BaseModel):
    name: str
    definition: str
    values: list[DimensionValue]
    page: int
    quote: str


class ExtractionResult(BaseModel):
    risks: list[ExtractedRisk]
    dimensions: list[Dimension]


def resolve_parents(risks: Sequence[ExtractedRisk]) -> list[int | None]:
    first_index_by_name: dict[str, int] = {}
    for index, risk in enumerate(risks):
        first_index_by_name.setdefault(risk.name, index)

    parents: list[int | None] = []
    for risk in risks:
        if not risk.parent:
            parents.append(None)
        elif risk.parent in first_index_by_name:
            parents.append(first_index_by_name[risk.parent])
        else:
            logger.warning(
                f"Placing {risk.name!r} at the top level: its parent {risk.parent!r}"
                + " is not among the extracted risks"
            )
            parents.append(None)

    resolved: list[int | None] = []
    for index, parent in enumerate(parents):
        if _leads_into_loop(index, parents):
            logger.warning(
                f"Placing {risks[index].name!r} at the top level:"
                + " its chain of parents loops"
            )
            resolved.append(None)
        else:
            resolved.append(parent)
    return resolved


def _leads_into_loop(start: int, parents: Sequence[int | None]) -> bool:
    visited = {start}
    current = parents[start]
    while current is not None:
        if current in visited:
            return True
        visited.add(current)
        current = parents[current]
    return False


async def extract_risks(
    client: LLMClient,
    document: PdfFile,
) -> ExtractionResult:
    messages = [Message(role="user", content=_EXTRACTION_PROMPT, files=(document,))]
    result = await client.generate_structured(messages, ExtractionResult)
    if result.usage is None:
        logger.info("No LLM usage returned")
    else:
        logger.info(f"Usage: {result.usage.model_dump_json()}")
    return _drop_repeated_summaries(result.value)


def _drop_repeated_summaries(extraction: ExtractionResult) -> ExtractionResult:
    risks = [
        risk.model_copy(
            update={
                "additional_info": [
                    _drop_repeated_summary(info) for info in risk.additional_info
                ]
            }
        )
        for risk in extraction.risks
    ]
    return extraction.model_copy(update={"risks": risks})


def _drop_repeated_summary(info: AdditionalInfo) -> AdditionalInfo:
    if _comparable(info.text) == _comparable(info.quote):
        return info.model_copy(update={"text": ""})
    return info


def _comparable(text: str) -> str:
    return " ".join(text.split()).lower()


_EXTRACTION_PROMPT = """
You are extracting the risk taxonomy from an academic paper about AI risks. You will output two typed lists: "risks" and "dimensions" (defined below). Nothing that is part of the paper's classificatory apparatus should be silently dropped — it is either a risk or a dimension.

Extract the paper's own explicit, structured content — the material the authors present in tables, figures, matrices, numbered lists, or clearly labeled sections/headings as their classification of AI risks. Do NOT extract risks that are merely mentioned in passing in prose, related work, or examples.

====================================================================
RISKS vs DIMENSIONS — the core distinction
====================================================================
A RISK is a category or item of harm the paper classifies (a kind of thing that can go wrong).

A DIMENSION is an axis / attribute / characterization used to describe, locate, or analyze risks — it answers "along what property do these risks vary?" rather than naming a harm. Its members are the axis's VALUES (e.g. the dimension "Timing" has values "Pre-Deployment" and "Post-Deployment"). A dimension is NOT a risk and must NOT appear in the risks list; but it is also NOT discarded — output it in the dimensions list, fully, with its values.

Two situations produce dimensions:

(1) CONSTITUTIVE AXES OF THE RISK TAXONOMY (the taxonomy IS a matrix/cross-tabulation).
    When the risk taxonomy is a matrix — one set of categories on the rows and a DIFFERENT set on the columns, with a named risk in each intersecting cell — then:
      - Each axis is a DIMENSION. Output it in "dimensions" with its values (the row labels are one dimension's values; the column labels are another dimension's values).
      - Each populated cell is a RISK. Output it in "risks" with "axis_links" mapping each dimension name to the value that cell takes on that axis.
      - Do NOT also output the axis labels themselves as risks. The risks are the cells.
    Example (Yampolskiy-style cause x timing matrix): dimensions = [{name:"Cause", values:[On Purpose, By Mistake, ...]}, {name:"Timing", values:[Pre-Deployment, Post-Deployment]}]; a cell risk = {name:"On Purpose - Pre-Deployment", axis_links:{"Cause":"On Purpose","Timing":"Pre-Deployment"}}.
    If a cell has no distinct name of its own, name it by its coordinates ("<row value> - <column value>").

(2) A SEPARATE CHARACTERIZATION / ANALYTICAL / MORPHOLOGICAL FRAMEWORK.
    Some papers present, ALONGSIDE their risk taxonomy, a distinct framework of attributes, scoring criteria, scenario parameters, or morphological classes/dimensions/conditions used to PROFILE or MODEL the risks rather than to enumerate harms. Output every element of that framework as DIMENSIONS (with the framework's sub-options as their values) — do NOT output them as risks, and do NOT drop them.
      - This holds EVEN WHEN a dimension's name contains a risk-related word (e.g. a morphological dimension called "Dominant Risk" or "Technical Risk", or a scoring attribute called "Severity"): if it is an axis along which risks are characterized, it is a dimension, not a risk.
      - A characterization dimension's values do NOT get axis_links unless the paper explicitly places specific named risks at specific values.

Deciding between a risk taxonomy and a characterization framework: the risk taxonomy is the artifact whose leaf items ARE the harms/kinds-of-risk; a characterization framework's leaf items are properties/settings/conditions that a risk could have. A paper may contain one, the other, or both. Extract both, each into the correct list.

COMPLETENESS OF A CHARACTERIZATION FRAMEWORK: such a framework may be spread across SEVERAL figures, tables, or sub-sections and may contain MANY dimensions (ten or more, sometimes grouped into higher-level classes/clusters). Capture EVERY labeled dimension across ALL of those figures/tables/sub-sections as its own dimension entry — do not stop at the few most salient ones, and do not capture only the ones whose names happen to contain a risk word. If the paper states a count (e.g. "14 nested dimensions"), your dimensions list for that framework should reach that count.

====================================================================
RISKS — completeness and structure
====================================================================
- Include every risk at every level of the risk taxonomy: top-level categories AND their subcategories, each as a separate entry.
- Read figures and diagrams carefully. If the taxonomy is drawn as a figure (tree, grid, or matrix), extract every labeled risk element in that figure, not only the ones also discussed in the body text.
- TABLE ROW-GROUPS: when a classification table visually groups blocks of rows under a spanning sub-header (a merged/left-hand cell labeling several rows at once), that sub-header is a REQUIRED intermediate category. Create it as its own entry and set it as the parent of every row in its block. Reproduce all levels the table shows (type -> row-group sub-header -> individual row).
- DO NOT INVENT CONTAINER NODES: do not create a synthetic parent (e.g. "Risk Classes", "Types of Risk") unless the paper itself names such a container as part of the taxonomy. If the paper states risks fall into N categories, those N categories ARE the top level (parent = null).
- EXAMPLES ARE NOT RISKS: if a figure/table presents an item merely as an EXAMPLE or illustration of a named risk (a parenthetical "e.g., …", an "Example:" callout, or a smaller instance sitting under a named cell), do NOT create a separate risk entry for it — fold it into that risk's additional_info. Only the taxonomy's own named categories/cells are risks. This keeps the risk count equal to the number of named taxonomy items, not inflated by illustrative examples.
- A hierarchical (tree) risk taxonomy uses "parent" for nesting. A matrix risk taxonomy uses "axis_links" for the cells (and may leave "parent" null, or set parent to one of the axis values — prefer axis_links for matrices). Use whichever the paper's structure actually is; do not force a matrix onto a plain hierarchy or vice versa.

For each RISK:
- name: the risk's name in the paper's own wording (verbatim or near-verbatim).
- definition: the paper's definition/description in the paper's own wording. If the paper gives ONLY a name/label (e.g. a bare figure cell) with no definition anywhere, set definition to "". NEVER invent, infer, or paraphrase a definition the paper does not state.
- additional_info: a list of supplementary units (see PROVENANCE below). Empty list if nothing beyond the definition.
- parent: exact name of this risk's parent category, or null for top-level. (For matrix cells prefer axis_links; parent may be null.)
- axis_links: for a matrix cell, a map {dimension_name: value_name} placing the risk on each constitutive axis; null/omit otherwise.
- page: the 1-indexed PDF page where the risk is named/defined.
- quote: a short verbatim quote from that page containing the risk name or definition; if the item is only a figure label, quote the label itself.

====================================================================
DIMENSIONS
====================================================================
For each DIMENSION output {name, definition, values, page, quote}:
- name: the dimension/axis name in the paper's wording.
- definition: the paper's description of what the dimension captures ("" if none stated).
- values: a list of {name, definition, page, quote} — one per value/option/condition the dimension can take. Include every value the paper lists. Each value's quote must be verbatim from its stated page ("" definition if none given).
- page / quote: where the dimension itself is named/introduced, with a verbatim quote.
Output an empty dimensions list if the paper has no axes or characterization framework.

====================================================================
QUOTE PROVENANCE — verbatim & contiguous
====================================================================
- Every "quote" (on risks, on additional_info units, on dimensions, and on dimension values) MUST be copied VERBATIM from the stated page: exact characters, in order, as one CONTIGUOUS passage of the source text.
- NEVER stitch together separated passages with "..." or ellipses. If you want to cite two non-adjacent sentences, use TWO separate additional_info units, each with its own contiguous quote — do not join them. A quote containing "..." is invalid.
- Copy the words exactly as printed, including any citation markers that fall inside the span (see CITATIONS). Do not silently delete a number or word to make a quote read cleanly.

additional_info units — GREEDY extraction of nearby elaboration:
- additional_info is a LIST of units, each {text, page, quote}. "text" may summarize/paraphrase the point; "quote" must be one contiguous verbatim passage from "page" that supports "text".
- Be GREEDY: for each risk, capture the supplementary material the paper provides about it — examples, subtypes, mechanisms, consequences, alternative views, notable caveats. Papers typically structure a risk as: a heading, a 1-2 sentence description (the definition), then 1-2 paragraphs of elaboration. That elaboration, usually located right after/near the definition, is exactly what additional_info should capture — use one unit per distinct point, each with its own contiguous verbatim quote.
- An empty list is acceptable ONLY when the paper genuinely offers nothing beyond the definition. Prefer capturing real elaboration over leaving it empty; never invent content, and never stitch quotes.

====================================================================
CITATIONS — keep markers, do not resolve
====================================================================
Academic text carries citation markers (bracket style "[110]" or superscript numerals that
appear fused to the preceding word in PDF text, e.g. "patterns52"). When a passage you copy
contains such markers, keep them exactly as printed — they are part of the verbatim text.
Do NOT hunt for or resolve references in the bibliography; no "[^N]" resolution units.

====================================================================
OUTPUT
====================================================================
Preserve the paper's own ordering and hierarchy. Include every taxonomy item exactly once. Return ONLY the JSON object specified below.


====================================================================
TABLE LAYOUT RULE — three-column taxonomy tables
====================================================================
Many taxonomy tables have the layout: category name | description | examples.
Each ROW of such a table is ONE taxonomy item: the name column is the item's
name, the description column is its definition, and the examples column becomes
additional_info units. NEVER emit the description or examples column content as
a separate child item — a "risk" whose name is a sentence of description text
is a table-parsing error.

additional_info "text" field: leave it EMPTY when the quote speaks for itself;
use it only to summarize a quote that is long or needs context. Never copy the
quote into "text".


Return ONLY a JSON object of the form:
{"risks": [{"name": str, "definition": str,
            "additional_info": [{"text": str, "page": int, "quote": str}],
            "parent": str-or-null,
            "axis_links": [{"dimension": str, "value": str}],
            "page": int, "quote": str}],
 "dimensions": [{"name": str, "definition": str,
                 "values": [{"name": str, "definition": str, "page": int, "quote": str}],
                 "page": int, "quote": str}]}
- "parent": the exact "name" of the parent risk category, or null for top-level categories.
- "axis_links": for a risk that sits at the intersection of taxonomy axes, a list of
  {dimension, value} pairs naming each axis and the value the risk takes on it; empty
  list if none.
- "page": the PDF page number (1-indexed) where the risk/dimension is named/defined.
- "quote": a short verbatim quote from that page supporting the extraction.
- "additional_info": a list of supplementary content units (examples, mechanisms,
  consequences); each unit's "quote" must be ONE CONTIGUOUS VERBATIM passage copied from
  the stated page (never stitch separate passages with "..."). Empty list if the paper
  offers nothing beyond the definition.
- "dimensions": the paper's characterization/analytical axes (dimensions OF risks, not
  risks themselves), each with its typed "values". Empty list if the paper has none.
"""

_MAX_PDF_BYTES = 8_000_000
_DOWNSAMPLED_IMAGE_DPI = 150
_DOWNSAMPLED_JPEG_QUALITY = 80


def _shrink_large_pdf(content: bytes, *, max_bytes: int) -> bytes:
    if len(content) <= max_bytes:
        return content
    downsampled = downsample_images(
        content,
        target_dpi=_DOWNSAMPLED_IMAGE_DPI,
        jpeg_quality=_DOWNSAMPLED_JPEG_QUALITY,
    )
    logger.info(
        f"Downsampled the PDF's images: {len(content) / 1e6:.1f} MB"
        + f" -> {len(downsampled) / 1e6:.1f} MB"
    )
    return min(content, downsampled, key=len)


async def _extract_one(
    record: DocumentRecord,
    *,
    llm: LLMClient,
    http_client: httpx.AsyncClient,
    settings: RiskRepositorySettings,
) -> None:
    with log_context(readable_id=record.readable_id):
        output_path = result_path(
            settings.output_dir, PipelineStage.EXTRACT, record.readable_id
        )
        if not settings.force and output_path.exists():
            return
        pdf_path = await get_pdf(
            record,
            cache_dir=settings.download_cache_dir,
            client=http_client,
        )
        if pdf_path is None:
            logger.warning("Skipping extraction: no PDF available")
            return
        content = _shrink_large_pdf(pdf_path.read_bytes(), max_bytes=_MAX_PDF_BYTES)
        document = PdfFile(filename=pdf_path.name, content=content)
        extraction = await extract_risks(llm, document)
        save(output_path, extraction)
        invalidate_downstream(
            settings.output_dir, PipelineStage.EXTRACT, record.readable_id
        )
        logger.info(
            f"Extracted {len(extraction.risks)} risks"
            + f" and {len(extraction.dimensions)} dimensions"
        )


async def run_extraction(
    records: list[DocumentRecord],
    *,
    llm: LLMClient,
    http_client: httpx.AsyncClient,
    settings: RiskRepositorySettings,
) -> None:
    runner = ConcurrentMap(
        max_concurrency=settings.concurrency,
        progress_description="Extracting",
    )
    async for _ in runner.map(
        records,
        _extract_one,
        llm=llm,
        http_client=http_client,
        settings=settings,
    ):
        pass
