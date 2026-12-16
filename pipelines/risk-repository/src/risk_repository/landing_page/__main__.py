import asyncio
import logging

from risk_repository.export.entries import build_entries
from risk_repository.export.sources import (
    fetch_documents,
    fetch_risks,
    fetch_taxonomy_records,
)
from risk_repository.landing_page.data import build_page_data
from risk_repository.landing_page.documents import fetch_document_details
from risk_repository.landing_page.settings import LandingPageSettings
from risk_repository.landing_page.taxonomy import (
    fetch_causal_terms,
    fetch_domain_terms,
)
from toolbox.airtable import AirtableClient
from toolbox.log import configure_logging


async def main() -> None:
    settings = LandingPageSettings()
    configure_logging(
        level=logging.INFO,
        filepath=settings.log_path,
        loggers_to_silence=["httpx"],
    )
    logger = logging.getLogger(__name__)
    base_id = settings.airtable_base_id

    async with AirtableClient(timeout=settings.airtable_timeout) as airtable:
        documents = await fetch_documents(
            airtable, base_id=base_id, table_name=settings.documents_table
        )
        document_details = await fetch_document_details(
            airtable, base_id=base_id, table_name=settings.documents_table
        )
        risks = await fetch_risks(
            airtable, base_id=base_id, table_name=settings.risks_table
        )
        taxonomy = await fetch_taxonomy_records(
            airtable,
            base_id=base_id,
            causal_table=settings.causal_taxonomy_table,
            domain_table=settings.domain_taxonomy_table,
        )
        causal_terms = await fetch_causal_terms(
            airtable, base_id=base_id, table_name=settings.causal_taxonomy_table
        )
        domain_terms = await fetch_domain_terms(
            airtable, base_id=base_id, table_name=settings.domain_taxonomy_table
        )

    data = build_page_data(
        build_entries(documents, risks, taxonomy),
        document_details=document_details,
        causal_terms=causal_terms,
        domain_terms=domain_terms,
    )
    settings.output.parent.mkdir(parents=True, exist_ok=True)
    settings.output.write_text(data.model_dump_json())
    counts = f"{len(data.documents)} documents and {len(data.entries)} risks and groups"
    logger.info(f"Wrote {counts} to {settings.output}")


if __name__ == "__main__":
    asyncio.run(main())
