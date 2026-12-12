import asyncio
import logging

from risk_repository.merge.plan import Problem, candidate_papers, plan_merge
from risk_repository.merge.report import summarize, write_plan
from risk_repository.merge.settings import MergeSettings
from risk_repository.merge.snapshot import load_snapshot
from risk_repository.merge.sources import (
    fetch_extractions,
    fetch_production_documents,
    fetch_reviews,
    fetch_risks,
    fetch_screened_papers,
    fetch_staff,
)
from risk_repository.merge.taxonomy import fetch_taxonomy
from risk_repository.merge.text import read_answers
from risk_repository.merge.write import apply_merge
from toolbox.airtable import AirtableClient, Table
from toolbox.log import configure_logging


async def main() -> None:
    settings = MergeSettings()
    if settings.apply_to_base not in (None, settings.airtable_base_id):
        raise SystemExit(
            f"--apply-to-base {settings.apply_to_base} does not match the base being "
            + f"read, {settings.airtable_base_id}"
        )
    configure_logging(
        level=logging.INFO,
        filepath=settings.log_path,
        loggers_to_silence=["httpx"],
    )
    base_id = settings.airtable_base_id
    text_answers = (
        read_answers(settings.text_answers) if settings.text_answers is not None else {}
    )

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
        taxonomy = await fetch_taxonomy(
            airtable,
            base_id=base_id,
            causal_table=settings.causal_taxonomy_table,
            domain_table=settings.domain_taxonomy_table,
        )

        candidates, problems = candidate_papers(screened, extractions)
        plans = plan_merge(
            candidates,
            risks=risks,
            reviews=reviews,
            production_documents=production_documents,
            staff=staff,
            staff_aliases=settings.staff_alias,
            deciding_reviewer=settings.deciding_reviewer,
            text_answers=text_answers,
        )
        write_plan(plans, problems, text_answers, settings.output_dir)
        print(summarize(plans, problems))
        print(f"\nWrote the plan to {settings.output_dir}")

        if settings.apply_to_base is not None:
            if settings.ready_only:
                to_write = [plan for plan in plans if not plan.is_blocked]
                outstanding: list[Problem] = []
                print(f"Writing only the {len(to_write)} ready papers")
            else:
                to_write, outstanding = plans, problems
            await apply_merge(
                to_write,
                outstanding,
                documents=Table(
                    airtable,
                    base_id=settings.apply_to_base,
                    table_name=settings.documents_table,
                ),
                risks=Table(
                    airtable,
                    base_id=settings.apply_to_base,
                    table_name=settings.production_risks_table,
                ),
                taxonomy=taxonomy,
                last_merged=load_snapshot(settings.previous_snapshot)
                if settings.previous_snapshot is not None
                else None,
                snapshot_dir=settings.output_dir / "snapshot",
            )


if __name__ == "__main__":
    asyncio.run(main())
