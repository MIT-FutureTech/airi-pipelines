import asyncio
import logging
from collections import Counter

from risk_repository.export.entries import EntryType, build_entries, write_entries
from risk_repository.export.settings import ExportSettings
from risk_repository.export.sources import (
    fetch_documents,
    fetch_risks,
    fetch_taxonomy_records,
)
from toolbox.airtable import AirtableClient
from toolbox.log import configure_logging


async def main() -> None:
    settings = ExportSettings()
    configure_logging(
        level=logging.INFO,
        filepath=settings.log_path,
        loggers_to_silence=["httpx"],
    )
    base_id = settings.airtable_base_id

    async with AirtableClient(timeout=settings.airtable_timeout) as airtable:
        documents = await fetch_documents(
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

    entries = build_entries(documents, risks, taxonomy)
    write_entries(entries, settings.output)
    types = Counter(entry.entry_type for entry in entries)
    print(f"Wrote {len(entries)} rows to {settings.output}:")
    for entry_type in EntryType:
        print(f"  {types[entry_type]:>6} {entry_type}")
    print(f"  {sum(entry.is_risk for entry in entries):>6} rows are risks")
    unpublished = sum(not document.live for document in documents)
    print(f"Left out {unpublished} documents that are not live, and their risks")


if __name__ == "__main__":
    asyncio.run(main())
