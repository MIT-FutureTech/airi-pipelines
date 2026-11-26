import asyncio
import logging

from risk_repository.merge.plan import candidate_papers, plan_merge
from risk_repository.merge.report import summarize, write_plan
from risk_repository.merge.settings import MergeSettings
from risk_repository.merge.sources import (
    fetch_extractions,
    fetch_production_documents,
    fetch_reviews,
    fetch_risks,
    fetch_screened_papers,
    fetch_staff,
)
from toolbox.airtable import AirtableClient
from toolbox.log import configure_logging


async def main() -> None:
    settings = MergeSettings()
    configure_logging(
        level=logging.INFO,
        filepath=settings.log_path,
        loggers_to_silence=["httpx"],
    )
    base_id = settings.airtable_base_id

    async with AirtableClient(timeout=settings.airtable_timeout) as airtable:
        screened = await fetch_screened_papers(
            airtable,
            base_id=base_id,
            table_name=settings.screening_table,
            view=settings.screening_view,
        )
        extractions = await fetch_extractions(
            airtable, base_id=base_id, table_name=settings.extractions_table
        )
        risks = await fetch_risks(
            airtable, base_id=base_id, table_name=settings.risks_table
        )
        reviews = await fetch_reviews(
            airtable, base_id=base_id, table_name=settings.reviews_table
        )
        production_documents = await fetch_production_documents(
            airtable, base_id=base_id, table_name=settings.documents_table
        )
        staff = await fetch_staff(
            airtable, base_id=base_id, table_name=settings.staff_table
        )

    candidates, problems = candidate_papers(screened, extractions)
    plans = plan_merge(
        candidates,
        risks=risks,
        reviews=reviews,
        production_documents=production_documents,
        staff=staff,
        staff_aliases=settings.staff_alias,
    )
    write_plan(plans, problems, settings.output_dir)
    print(summarize(plans, problems))
    print(f"\nWrote the plan to {settings.output_dir}")


if __name__ == "__main__":
    asyncio.run(main())
