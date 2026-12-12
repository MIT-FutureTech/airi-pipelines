import logging
from collections.abc import Mapping, Sequence
from pathlib import Path

from pydantic import BaseModel

from risk_repository.merge.evidence import serialize_evidence
from risk_repository.merge.plan import (
    PaperPlan,
    PlannedDocument,
    PlannedRisk,
    Problem,
    Severity,
)
from risk_repository.merge.snapshot import (
    Snapshot,
    SnapshotRecord,
    compare_records,
    save_snapshot,
)
from risk_repository.merge.taxonomy import Taxonomy
from risk_repository.restructure.write import BlockedPlanError, ensure_tree_fields
from toolbox.airtable import FieldSpec, JsonObject, Table, UpdateRecord

logger = logging.getLogger(__name__)

SOURCE_ID_FIELD = "Source_ReadableId"
WRITTEN_DOCUMENT_FIELDS = frozenset(
    {
        "QuickRef",
        "PaperID",
        "DocTitle",
        "DocAuthors",
        "DocAuthors_Short",
        "PublishedDate",
        "DOI",
        "URL",
        "DocType",
        "DocExtractor",
        "Systematic Review Docs",
    }
)
WRITTEN_RISK_FIELDS = frozenset(
    {
        "Ev_ID",
        "Document_ID",
        SOURCE_ID_FIELD,
        "Name",
        "Description",
        "Description_page",
        "Additional evidence",
        "CausalTax_Entity (Synced)",
        "CausalTax_Intent (Synced)",
        "CausalTax_Timing (Synced)",
        "Domain Category (Synced)",
        "Subdomain Category (Synced)",
        "Parent",
    }
)


class MergedRowsChangedError(Exception):
    pass


class RiskWrites(BaseModel, frozen=True):
    """How to bring one paper's production risks in line with its plan.

    `creates` and `updates` set every field but the parent, which can only be linked
    once every row exists. `stale` lists source IDs an earlier run copied that the
    plan no longer has; they are reported, not deleted.
    """

    creates: list[JsonObject]
    updates: list[UpdateRecord]
    stale: list[str]


def check_ready(plans: Sequence[PaperPlan], problems: Sequence[Problem]) -> None:
    """Raise BlockedPlanError unless every paper is ready to copy.

    `problems` are those that belong to no single paper's plan.
    """
    blocked = [
        *(plan.document.quick_ref for plan in plans if plan.is_blocked),
        *(
            problem.paper
            for problem in problems
            if problem.severity == Severity.BLOCKING
        ),
    ]
    if blocked:
        raise BlockedPlanError(f"Papers still blocked: {', '.join(blocked)}")


def check_unchanged(last_merged: Snapshot | None, in_airtable: Snapshot) -> None:
    """Raise MergedRowsChangedError if anyone has changed the rows an earlier run wrote.

    A rerun overwrites those rows, so any edit made in Airtable since must be moved to
    the 2026 tables or undone first. Without a snapshot, Airtable must hold no merged
    rows at all.
    """
    if last_merged is None:
        if in_airtable.risks:
            raise MergedRowsChangedError(
                f"Production already holds {len(in_airtable.risks)} merged risks; "
                + "pass the snapshot the last write saved"
            )
        return
    differences = [
        *compare_records(
            last_merged.documents,
            in_airtable.documents,
            table="Documents",
            fields=WRITTEN_DOCUMENT_FIELDS,
            label_field="QuickRef",
        ),
        *compare_records(
            last_merged.risks,
            in_airtable.risks,
            table="AI Risk Database",
            fields=WRITTEN_RISK_FIELDS,
            label_field=SOURCE_ID_FIELD,
        ),
    ]
    if differences:
        lines = [
            f"  {d.table} {d.label} {d.field}: last merged {d.last_merged!r}, "
            + f"in Airtable now {d.in_airtable!r}"
            for d in differences
        ]
        raise MergedRowsChangedError(
            f"{len(differences)} fields differ from the snapshot of the last write:\n"
            + "\n".join(lines)
        )


def document_fields(document: PlannedDocument) -> JsonObject:
    if document.doc_type is None:
        raise ValueError(f"{document.quick_ref} has no document type")
    return {
        "QuickRef": document.quick_ref,
        "PaperID": document.paper_id,
        "DocTitle": document.title,
        "DocAuthors": document.authors,
        "DocAuthors_Short": document.authors_short,
        "PublishedDate": document.published_date.isoformat(),
        "DOI": document.doi,
        "URL": document.url,
        "DocType": document.doc_type.value,
        "DocExtractor": list(document.extractor_ids),
        "Systematic Review Docs": document.systematic_review,
    }


def risk_fields(
    risk: PlannedRisk,
    *,
    document_record_id: str,
    taxonomy: Taxonomy,
) -> JsonObject:
    """A risk's fields, except its parent. Groups get no taxonomy links."""
    links = taxonomy.links(risk.coding) if risk.coding else None
    return {
        "Ev_ID": risk.ev_id,
        "Document_ID": [document_record_id],
        SOURCE_ID_FIELD: risk.source_readable_id,
        "Name": risk.name,
        "Description": risk.description,
        "Description_page": risk.description_page,
        "Additional evidence": serialize_evidence(risk.additional_evidence),
        "CausalTax_Entity (Synced)": [links.entity] if links else [],
        "CausalTax_Intent (Synced)": [links.intent] if links else [],
        "CausalTax_Timing (Synced)": [links.timing] if links else [],
        "Domain Category (Synced)": [links.domain] if links else [],
        "Subdomain Category (Synced)": [links.subdomain] if links else [],
    }


def risk_writes(
    plan: PaperPlan,
    *,
    document_record_id: str,
    taxonomy: Taxonomy,
    existing: Mapping[str, str],
) -> RiskWrites:
    """Split a paper's risks into rows to create and rows an earlier run copied.

    `existing` maps the source IDs already in production to their record IDs.
    """
    creates: list[JsonObject] = []
    updates: list[UpdateRecord] = []
    for risk in plan.risks:
        fields = risk_fields(
            risk, document_record_id=document_record_id, taxonomy=taxonomy
        )
        if risk.source_readable_id in existing:
            updates.append(
                UpdateRecord(id=existing[risk.source_readable_id], fields=fields)
            )
        else:
            creates.append(fields)
    planned = {risk.source_readable_id for risk in plan.risks}
    prefix = f"{plan.document.quick_ref}."
    stale = sorted(
        source_id
        for source_id in existing
        if source_id.startswith(prefix) and source_id not in planned
    )
    return RiskWrites(creates=creates, updates=updates, stale=stale)


def parent_updates(
    plan: PaperPlan,
    record_ids: Mapping[str, str],
) -> list[UpdateRecord]:
    """Link each of a paper's risks to its parent, given every row's record ID."""
    source_ids = {risk.ev_id: risk.source_readable_id for risk in plan.risks}
    return [
        UpdateRecord(
            id=record_ids[risk.source_readable_id],
            fields={
                "Parent": [record_ids[source_ids[risk.parent_ev_id]]]
                if risk.parent_ev_id
                else []
            },
        )
        for risk in plan.risks
    ]


async def take_snapshot(documents: Table, risks: Table) -> Snapshot:
    """Read the rows earlier runs wrote: every risk with a source ID, and its document."""
    merged_risks = [
        SnapshotRecord(id=record.id, fields=record.fields)
        async for record in risks.iterate(formula=f"{{{SOURCE_ID_FIELD}}} != ''")
    ]
    document_ids: set[str] = set()
    for risk in merged_risks:
        links = risk.fields["Document_ID"]
        if not isinstance(links, list) or len(links) != 1:
            raise ValueError(f"Merged risk {risk.id} has document {links!r}")
        document_ids.add(str(links[0]))
    merged_documents = [
        SnapshotRecord(id=record.id, fields=record.fields)
        async for record in documents.iterate()
        if record.id in document_ids
    ]
    return Snapshot(documents=tuple(merged_documents), risks=tuple(merged_risks))


async def apply_merge(
    plans: Sequence[PaperPlan],
    problems: Sequence[Problem],
    *,
    documents: Table,
    risks: Table,
    taxonomy: Taxonomy,
    last_merged: Snapshot | None,
    snapshot_dir: Path,
) -> None:
    """Copy every paper into production, updating anything an earlier run copied.

    Refuses to write if the rows an earlier run copied have changed since `last_merged`
    was taken. Afterwards, saves a snapshot of every merged row to `snapshot_dir`.
    """
    check_ready(plans, problems)
    await ensure_tree_fields(risks)
    await risks.ensure_fields({SOURCE_ID_FIELD: FieldSpec(type="singleLineText")})
    current = await take_snapshot(documents, risks)
    check_unchanged(last_merged, current)
    existing = {
        str(record.fields[SOURCE_ID_FIELD]): record.id for record in current.risks
    }

    for plan in plans:
        document_record_id = await _write_document(documents, plan.document)
        writes = risk_writes(
            plan,
            document_record_id=document_record_id,
            taxonomy=taxonomy,
            existing=existing,
        )
        created = await risks.batch_create(writes.creates)
        await risks.batch_update(writes.updates)
        record_ids = {
            **existing,
            **{str(record.fields[SOURCE_ID_FIELD]): record.id for record in created},
        }
        await risks.batch_update(parent_updates(plan, record_ids))
        logger.info(
            f"{plan.document.quick_ref}: created {len(writes.creates)} risks, "
            + f"updated {len(writes.updates)}"
        )
        if writes.stale:
            logger.warning(
                f"{plan.document.quick_ref}: production has risks the plan no longer "
                + f"has: {', '.join(writes.stale)}"
            )

    save_snapshot(await take_snapshot(documents, risks), snapshot_dir)
    logger.info(f"Saved a snapshot of the merged rows to {snapshot_dir}")


async def _write_document(documents: Table, document: PlannedDocument) -> str:
    fields = document_fields(document)
    if document.record_id is None:
        [record] = await documents.batch_create([fields])
        return record.id
    await documents.batch_update([UpdateRecord(id=document.record_id, fields=fields)])
    return document.record_id
