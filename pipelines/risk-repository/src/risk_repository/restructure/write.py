import logging
from collections.abc import Sequence

from risk_repository.merge.evidence import serialize_evidence
from risk_repository.restructure.plan import PaperRestructure
from toolbox.airtable import FieldSpec, Table, UpdateRecord

logger = logging.getLogger(__name__)


class BlockedPlanError(Exception):
    """The plan still has blocking problems, so nothing may be written."""


def restructure_updates(plans: Sequence[PaperRestructure]) -> list[UpdateRecord]:
    """The field changes that give every existing row its place in the tree.

    Raises BlockedPlanError if any paper is blocked: a partly restructured table
    would hold two shapes at once.
    """
    blocked = [plan.paper for plan in plans if plan.is_blocked]
    if blocked:
        raise BlockedPlanError(f"Papers still blocked: {', '.join(blocked)}")
    return [
        UpdateRecord(
            id=risk.record_id,
            fields={
                "Name": risk.name,
                "Parent": [risk.parent_record_id] if risk.parent_record_id else [],
                "Additional evidence": serialize_evidence(risk.evidence.items),
            },
        )
        for plan in plans
        for risk in plan.risks
    ]


async def ensure_tree_fields(table: Table) -> None:
    """Add the fields that hold each row's label and parent, if they are missing."""
    schema = await table.schema()
    created = await table.ensure_fields(
        {
            "Name": FieldSpec(type="multilineText"),
            "Parent": FieldSpec(
                type="multipleRecordLinks",
                options={"linkedTableId": schema.id},
            ),
        }
    )
    for name, was_created in created.items():
        if was_created:
            logger.info(f"Created field {name!r}")


async def apply_restructure(table: Table, updates: Sequence[UpdateRecord]) -> None:
    await ensure_tree_fields(table)
    await table.batch_update(updates)
    logger.info(f"Updated {len(updates)} rows")
