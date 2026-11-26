import asyncio
import logging

from risk_repository.restructure.plan import plan_restructure
from risk_repository.restructure.report import summarize, write_restructure
from risk_repository.restructure.settings import RestructureSettings
from risk_repository.restructure.sheet import read_published_evidence
from risk_repository.restructure.sources import fetch_production_risks
from toolbox.airtable import AirtableClient
from toolbox.log import configure_logging


async def main() -> None:
    settings = RestructureSettings()
    configure_logging(
        level=logging.INFO,
        filepath=settings.log_path,
        loggers_to_silence=["httpx"],
    )
    published = read_published_evidence(settings.published_sheet)
    async with AirtableClient(timeout=settings.airtable_timeout) as airtable:
        risks = await fetch_production_risks(
            airtable,
            base_id=settings.airtable_base_id,
            table_name=settings.risks_table,
        )

    plans, problems = plan_restructure(risks, published)
    write_restructure(plans, problems, settings.output_dir)
    print(summarize(plans, problems))
    print(f"\nWrote the plan to {settings.output_dir}")


if __name__ == "__main__":
    asyncio.run(main())
