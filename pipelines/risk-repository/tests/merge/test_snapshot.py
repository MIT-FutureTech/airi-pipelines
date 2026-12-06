from pathlib import Path

from risk_repository.merge.snapshot import (
    PRESENT,
    ROW,
    Difference,
    Snapshot,
    SnapshotRecord,
    compare_records,
    load_snapshot,
    save_snapshot,
)
from toolbox.airtable import JsonValue

FIELDS = frozenset({"Name", "Parent"})
RISK = SnapshotRecord(
    id="rec1",
    fields={"Source_ReadableId": "Doe2025.01", "Name": "Risk", "Parent": ["rec0"]},
)


def compare(
    last_merged: list[SnapshotRecord], in_airtable: list[SnapshotRecord]
) -> list[Difference]:
    return compare_records(
        last_merged,
        in_airtable,
        table="AI Risk Database",
        fields=FIELDS,
        label_field="Source_ReadableId",
    )


def with_fields(record: SnapshotRecord, **fields: JsonValue) -> SnapshotRecord:
    return record.model_copy(update={"fields": {**record.fields, **fields}})


class TestSnapshotFiles:
    def test_round_trips(self, tmp_path: Path) -> None:
        snapshot = Snapshot(
            documents=(SnapshotRecord(id="recDoc", fields={"QuickRef": "Doe2025"}),),
            risks=(RISK,),
        )

        save_snapshot(snapshot, tmp_path / "snapshot")

        assert load_snapshot(tmp_path / "snapshot") == snapshot


class TestCompareRecords:
    def test_finds_nothing_when_unchanged(self) -> None:
        assert compare([RISK], [RISK]) == []

    def test_reports_a_changed_field(self) -> None:
        differences = compare([RISK], [with_fields(RISK, Name="Renamed")])

        assert differences == [
            Difference(
                table="AI Risk Database",
                record_id="rec1",
                label="Doe2025.01",
                field="Name",
                last_merged="Risk",
                in_airtable="Renamed",
            )
        ]

    def test_ignores_fields_it_was_not_asked_about(self) -> None:
        assert compare([RISK], [with_fields(RISK, Live=1)]) == []

    def test_treats_a_missing_field_as_empty(self) -> None:
        emptied = with_fields(RISK, Parent=[])
        omitted = SnapshotRecord(
            id="rec1",
            fields={"Source_ReadableId": "Doe2025.01", "Name": "Risk"},
        )

        assert compare([emptied], [omitted]) == []

    def test_reports_a_deleted_row(self) -> None:
        differences = compare([RISK], [])

        assert [(d.field, d.last_merged, d.in_airtable) for d in differences] == [
            (ROW, PRESENT, None)
        ]

    def test_reports_an_added_row(self) -> None:
        differences = compare([], [RISK])

        assert [
            (d.label, d.field, d.last_merged, d.in_airtable) for d in differences
        ] == [("Doe2025.01", ROW, None, PRESENT)]
