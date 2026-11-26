import csv
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path

from risk_repository.merge.evidence import serialize_evidence
from risk_repository.merge.plan import PaperPlan, PlannedRisk, Problem, Severity

DOCUMENT_COLUMNS = [
    "QuickRef",
    "PaperID",
    "Blocked",
    "DocTitle",
    "DocAuthors",
    "DocAuthors_Short",
    "PublishedDate",
    "DOI",
    "URL",
    "DocType",
    "DocExtractor",
    "Systematic Review Docs",
]
RISK_COLUMNS = [
    "Ev_ID",
    "Parent",
    "Document_ID",
    "Source_ReadableId",
    "Name",
    "Is Leaf",
    "Description",
    "Description_page",
    "Additional evidence",
    "CausalTax_Entity (Synced)",
    "CausalTax_Intent (Synced)",
    "CausalTax_Timing (Synced)",
    "Domain Category (Synced)",
    "Subdomain Category (Synced)",
]
PROBLEM_COLUMNS = ["Severity", "Kind", "Paper", "ReadableId", "Detail"]


def write_plan(
    plans: Sequence[PaperPlan],
    problems: Sequence[Problem],
    output_dir: Path,
) -> None:
    """Write the planned rows and every problem as CSV files in `output_dir`.

    Links are written as the identifiers people read: a parent as its Ev_ID, a
    document as its QuickRef and a taxonomy entry as its code.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(
        output_dir / "documents.csv",
        DOCUMENT_COLUMNS,
        (
            {
                "QuickRef": plan.document.quick_ref,
                "PaperID": plan.document.paper_id,
                "Blocked": plan.is_blocked,
                "DocTitle": plan.document.title,
                "DocAuthors": plan.document.authors,
                "DocAuthors_Short": plan.document.authors_short,
                "PublishedDate": plan.document.published_date.isoformat(),
                "DOI": plan.document.doi,
                "URL": plan.document.url,
                "DocType": plan.document.doc_type,
                "DocExtractor": " ".join(plan.document.extractor_ids),
                "Systematic Review Docs": plan.document.systematic_review,
            }
            for plan in plans
        ),
    )
    _write_csv(
        output_dir / "risks.csv",
        RISK_COLUMNS,
        (_risk_row(risk) for plan in plans for risk in plan.risks),
    )
    _write_csv(
        output_dir / "problems.csv",
        PROBLEM_COLUMNS,
        (
            {
                "Severity": problem.severity,
                "Kind": problem.kind,
                "Paper": problem.paper,
                "ReadableId": problem.readable_id,
                "Detail": problem.detail,
            }
            for problem in all_problems(plans, problems)
        ),
    )


def _risk_row(risk: PlannedRisk) -> dict[str, object]:
    coding = risk.coding
    return {
        "Ev_ID": risk.ev_id,
        "Parent": risk.parent_ev_id,
        "Document_ID": risk.quick_ref,
        "Source_ReadableId": risk.source_readable_id,
        "Name": risk.name,
        "Is Leaf": risk.is_leaf,
        "Description": risk.description,
        "Description_page": risk.description_page,
        "Additional evidence": serialize_evidence(risk.additional_evidence),
        "CausalTax_Entity (Synced)": coding.entity if coding else None,
        "CausalTax_Intent (Synced)": coding.intent if coding else None,
        "CausalTax_Timing (Synced)": coding.timing if coding else None,
        "Domain Category (Synced)": coding.domain if coding else None,
        "Subdomain Category (Synced)": coding.subdomain if coding else None,
    }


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
    plans: Iterable[PaperPlan],
    problems: Iterable[Problem],
) -> list[Problem]:
    return [*problems, *(problem for plan in plans for problem in plan.problems)]


def summarize(plans: Sequence[PaperPlan], problems: Sequence[Problem]) -> str:
    ready = [plan for plan in plans if not plan.is_blocked]
    risks = [risk for plan in plans for risk in plan.risks]
    leaves = [risk for risk in risks if risk.is_leaf]
    coded = [risk for risk in leaves if risk.coding is not None]
    lines = [
        (
            f"Papers: {len(plans)} planned, {len(ready)} ready, "
            f"{len(plans) - len(ready)} blocked"
        ),
        f"Risks: {len(risks)} rows, {len(leaves)} leaves, {len(coded)} leaves coded",
        "",
        "Problems:",
    ]
    counts = Counter(
        (problem.severity, problem.kind) for problem in all_problems(plans, problems)
    )
    for (severity, kind), count in sorted(counts.items()):
        lines.append(f"  {severity:<8} {kind:<24} {count:>5}")
    blocked = [plan for plan in plans if plan.is_blocked]
    if blocked:
        lines += ["", "Blocked papers:"]
        for plan in blocked:
            kinds = Counter(
                problem.kind
                for problem in plan.problems
                if problem.severity == Severity.BLOCKING
            )
            reasons = ", ".join(f"{kind} ({count})" for kind, count in kinds.items())
            lines.append(f"  {plan.document.quick_ref:<16} {reasons}")
    return "\n".join(lines)
