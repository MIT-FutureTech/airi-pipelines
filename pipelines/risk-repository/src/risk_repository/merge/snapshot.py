from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, TypeAdapter

from toolbox.airtable import JsonObject, JsonValue

DOCUMENTS_FILE = "documents.json"
RISKS_FILE = "risks.json"
ROW = "(row)"
PRESENT = "present"


class SnapshotRecord(BaseModel, frozen=True):
    id: str
    fields: JsonObject


class Snapshot(BaseModel, frozen=True):
    """The production rows a merge wrote, as Airtable held them just afterwards."""

    documents: tuple[SnapshotRecord, ...]
    risks: tuple[SnapshotRecord, ...]


class Difference(BaseModel, frozen=True):
    """A field that differs between a snapshot and Airtable now.

    A row that exists on only one side has `field` set to ROW, and PRESENT on the side
    that has it.
    """

    table: str
    record_id: str
    label: str
    field: str
    last_merged: JsonValue
    in_airtable: JsonValue


_RECORDS_ADAPTER = TypeAdapter(list[SnapshotRecord])


def save_snapshot(snapshot: Snapshot, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, records in (
        (DOCUMENTS_FILE, snapshot.documents),
        (RISKS_FILE, snapshot.risks),
    ):
        (directory / name).write_bytes(
            _RECORDS_ADAPTER.dump_json(list(records), indent=1)
        )


def load_snapshot(directory: Path) -> Snapshot:
    return Snapshot(
        documents=tuple(
            _RECORDS_ADAPTER.validate_json((directory / DOCUMENTS_FILE).read_bytes())
        ),
        risks=tuple(
            _RECORDS_ADAPTER.validate_json((directory / RISKS_FILE).read_bytes())
        ),
    )


def compare_records(
    last_merged: Sequence[SnapshotRecord],
    in_airtable: Sequence[SnapshotRecord],
    *,
    table: str,
    fields: frozenset[str],
    label_field: str,
) -> list[Difference]:
    """List the differences in `fields` between two sets of one table's rows.

    A field missing from a record counts as empty, as Airtable omits empty fields.
    """
    before = {record.id: record.fields for record in last_merged}
    after = {record.id: record.fields for record in in_airtable}
    differences: list[Difference] = []
    for record_id in sorted(before.keys() | after.keys()):
        old, new = before.get(record_id), after.get(record_id)
        label = str((old or new or {}).get(label_field, ""))
        if old is None or new is None:
            differences.append(
                Difference(
                    table=table,
                    record_id=record_id,
                    label=label,
                    field=ROW,
                    last_merged=PRESENT if old is not None else None,
                    in_airtable=PRESENT if new is not None else None,
                )
            )
            continue
        differences.extend(
            Difference(
                table=table,
                record_id=record_id,
                label=label,
                field=field,
                last_merged=_empty_as_none(old.get(field)),
                in_airtable=_empty_as_none(new.get(field)),
            )
            for field in sorted(fields)
            if _empty_as_none(old.get(field)) != _empty_as_none(new.get(field))
        )
    return differences


def _empty_as_none(value: JsonValue) -> JsonValue:
    return None if value in ("", []) else value
