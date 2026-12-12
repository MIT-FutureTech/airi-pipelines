import csv
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

from risk_repository.merge.evidence import serialize_evidence
from risk_repository.merge.plan import Severity
from risk_repository.restructure.evidence import EvidenceSource
from risk_repository.restructure.plan import PaperRestructure, Problem

ROW_COLUMNS = [
    "Record ID",
    "Ev_ID",
    "Parent",
    "Name",
    "Is Leaf",
    "Additional evidence",
    "Evidence source",
]
PROBLEM_COLUMNS = ["Severity", "Kind", "Paper", "Ev_ID", "Detail"]
DIFFERENCE_COLUMNS = ["Ev_ID", "Only in Airtable", "Only in the Sheet"]
QUOTE_SEPARATOR = "\n\n"


def write_restructure(
    plans: Sequence[PaperRestructure],
    problems: Sequence[Problem],
    output_dir: Path,
) -> None:
    """Write the planned fields, every problem, and the evidence to reconcile.

    A parent is written as its Ev_ID.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    risks = [risk for plan in plans for risk in plan.risks]
    _write_csv(
        output_dir / "rows.csv",
        ROW_COLUMNS,
        (
            {
                "Record ID": risk.record_id,
                "Ev_ID": risk.ev_id,
                "Parent": risk.parent_ev_id,
                "Name": risk.name,
                "Is Leaf": risk.is_leaf,
                "Additional evidence": serialize_evidence(risk.evidence.items),
                "Evidence source": risk.evidence.source,
            }
            for risk in risks
        ),
    )
    _write_csv(
        output_dir / "problems.csv",
        PROBLEM_COLUMNS,
        (
            {
                "Severity": problem.severity,
                "Kind": problem.kind,
                "Paper": problem.paper,
                "Ev_ID": problem.ev_id,
                "Detail": problem.detail,
            }
            for problem in all_problems(plans, problems)
        ),
    )
    _write_csv(
        output_dir / "evidence_differences.csv",
        DIFFERENCE_COLUMNS,
        (
            {
                "Ev_ID": risk.ev_id,
                "Only in Airtable": QUOTE_SEPARATOR.join(risk.evidence.airtable_only),
                "Only in the Sheet": QUOTE_SEPARATOR.join(risk.evidence.sheet_only),
            }
            for risk in risks
            if risk.evidence.source == EvidenceSource.AIRTABLE
        ),
    )


def _write_csv(
    path: Path,
    columns: Sequence[str],
    rows: Iterable[dict[str, object]],
) -> None:
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def all_problems(
    plans: Iterable[PaperRestructure],
    problems: Iterable[Problem],
) -> list[Problem]:
    return [*(problem for plan in plans for problem in plan.problems), *problems]


def summarize(plans: Sequence[PaperRestructure], problems: Sequence[Problem]) -> str:
    ready = [plan for plan in plans if not plan.is_blocked]
    risks = [risk for plan in plans for risk in plan.risks]
    sources = Counter(risk.evidence.source for risk in risks)
    lines = [
        f"Papers: {len(plans)}, {len(ready)} ready, {len(plans) - len(ready)} blocked",
        f"Rows: {len(risks)}, {sum(risk.is_leaf for risk in risks)} leaves",
        "Evidence taken from: "
        + ", ".join(f"{source} {count}" for source, count in sorted(sources.items())),
        "",
        "Problems:",
    ]
    counts = Counter(
        (problem.severity, problem.kind) for problem in all_problems(plans, problems)
    )
    for (severity, kind), count in sorted(counts.items()):
        lines.append(f"  {severity:<8} {kind:<30} {count:>5}")
    blocked = [plan for plan in plans if plan.is_blocked]
    if blocked:
        lines += ["", "Blocked papers:"]
        for plan in blocked:
            reasons = Counter(
                problem.kind
                for problem in plan.problems
                if problem.severity == Severity.BLOCKING
            )
            listed = ", ".join(f"{kind} ({count})" for kind, count in reasons.items())
            lines.append(f"  {plan.paper:<4} {listed}")
    return "\n".join(lines)
