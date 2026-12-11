import logging
from collections.abc import Sequence
from typing import Protocol

import httpx
from pydantic import BaseModel, Field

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


class ExtractedRisk(BaseModel):
    supporting_quote: str = Field(
        description="A verbatim quote from the document that supports this risk entry.",
    )
    description: str = Field(
        description="A close paraphrase of how the authors describe this risk.",
    )
    category: str = Field(
        description="The risk category name in the authors' exact wording. For a category-level entry this is the category itself; for a subcategory-level entry it is the parent category. Empty only if the document names no category.",
    )
    subcategory: str = Field(
        description="The risk subcategory name in the authors' exact wording, or empty string for a category-level entry (a top-level risk with no subcategory).",
    )


class ExtractionResult(BaseModel):
    risks: list[ExtractedRisk]


class RiskWithParent(Protocol):
    name: str
    parent: str | None


def resolve_parents(risks: Sequence[RiskWithParent]) -> list[int | None]:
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
    messages = [
        Message(role="system", content=EXTRACTION_SYSTEM_PROMPT),
        Message(role="user", content=_EXTRACTION_USER_PROMPT, files=(document,)),
    ]
    result = await client.generate_structured(messages, ExtractionResult)
    if result.usage is None:
        logger.info("No LLM usage returned")
    else:
        logger.info(f"Usage: {result.usage.model_dump_json()}")
    return result.value


EXTRACTION_SYSTEM_PROMPT = """
You are a research assistant for the AI Risk Repository, a living database of AI risks
classified according to multiple taxonomies. The documents you read propose frameworks,
taxonomies, or other structured classifications of AI risks. Your task is to extract the
named risk categories and subcategories that make up a document's classification.

## What to extract

- Extract the risks the document's framework explicitly names or labels, covering the top two levels of its hierarchy: its risk categories and their subcategories. If the framework is deeper, the top two levels are enough; if it has only one level, extract that level.
- Produce a separate entry for each named category and for each named subcategory:
  - For a category, put its name in `category` and leave `subcategory` empty.
  - For a subcategory, put its parent category's name in `category` and the subcategory's name in `subcategory`.
- Do not invent risks the framework does not name, do not split a single named risk into several entries, and do not merge distinct named risks.
- If the document does not lay out a structured set of named risks, extract only the risks it explicitly labels; do not enumerate every risk it mentions in passing.
- If the document contains no extractable AI risks, return an empty list.

## How to fill each entry

- Use the authors' exact category and subcategory names. Do not rephrase, generalize, or standardize them.
- Write the description as a close paraphrase of how the authors describe that specific category or subcategory.
- Include a verbatim supporting quote from the document for that category or subcategory.

When generating your response, follow the field order of the schema: the first field in the schema should be the first field of your response.
"""

_EXTRACTION_USER_PROMPT = """
Extract the named risk categories and subcategories from the attached document.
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
        logger.info(f"Extracted {len(extraction.risks)} risks")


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
