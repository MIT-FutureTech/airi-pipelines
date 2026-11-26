import csv
from pathlib import Path

from risk_repository.restructure.sheet import PublishedEvidence, read_published_evidence

HEADER = [
    "Title",
    "Ev_ID",
    "Category level",
    "Risk category",
    "Additional ev.",
    "p.AddEv",
]


def write_sheet(path: Path, rows: list[list[str]]) -> Path:
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["A banner", "", "", "", "", ""])
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path


class TestReadPublishedEvidence:
    def test_collects_inline_and_lettered_items_in_order(self, tmp_path: Path) -> None:
        sheet = write_sheet(
            tmp_path / "sheet.csv",
            [
                ["Paper", "01.00.00", "Paper", "", "", ""],
                ["Paper", "01.01.00.b", "Additional evidence", "", "Third", "9"],
                ["Paper", "01.01.00", "Risk Category", "Risk", " First ", "4"],
                ["Paper", "01.01.00.a", "Additional evidence", "", "Second", "7-8"],
            ],
        )

        assert read_published_evidence(sheet) == {
            "01.01.00": (
                PublishedEvidence(quote="First", page="4"),
                PublishedEvidence(quote="Second", page="7-8"),
                PublishedEvidence(quote="Third", page="9"),
            )
        }

    def test_accepts_letters_without_a_dot(self, tmp_path: Path) -> None:
        sheet = write_sheet(
            tmp_path / "sheet.csv",
            [["Paper", "01.01.02a", "Additional evidence", "", "Only", ""]],
        )

        assert read_published_evidence(sheet) == {
            "01.01.02": (PublishedEvidence(quote="Only", page=""),)
        }

    def test_drops_empty_items(self, tmp_path: Path) -> None:
        sheet = write_sheet(
            tmp_path / "sheet.csv",
            [
                ["Paper", "01.01.01", "Risk Sub-Category", "Risk", "", "3"],
                ["Paper", "01.01.01.a", "Additional evidence", "", " ", "4"],
            ],
        )

        assert read_published_evidence(sheet) == {}
