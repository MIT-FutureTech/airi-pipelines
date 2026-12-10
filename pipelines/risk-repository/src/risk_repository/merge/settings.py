from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings

from risk_repository.classify_pending.settings import (
    DEFAULT_REVIEWS_TABLE,
    DEFAULT_RISKS_TABLE,
)
from risk_repository.settings import DEFAULT_AIRTABLE_BASE_ID, DEFAULT_AIRTABLE_TIMEOUT

DEFAULT_SCREENING_TABLE = "Full-Text Screening"
DEFAULT_SCREENING_VIEW = "viwATF5Gd6zwiizQt"
DEFAULT_EXTRACTIONS_TABLE = "Proposed Extractions"
DEFAULT_DOCUMENTS_TABLE = "Documents"
DEFAULT_STAFF_TABLE = "Staff"
DEFAULT_PRODUCTION_RISKS_TABLE = "AI Risk Database"
DEFAULT_CAUSAL_TAXONOMY_TABLE = "Causal Taxonomy (Synced)"
DEFAULT_DOMAIN_TAXONOMY_TABLE = "Domain Taxonomy (Synced)"


class MergeSettings(
    BaseSettings,
    cli_parse_args=True,
    cli_enforce_required=True,
    cli_kebab_case=True,
    cli_implicit_flags=True,
    cli_hide_none_type=True,
    cli_prog_name="merge",
):
    """Plan, and optionally write, the production rows for newly reviewed papers."""

    output_dir: Path = Field(
        default=...,
        description="""
            Directory to write the planned rows and problems to, and the snapshot of
            merged rows after a write
        """,
    )
    previous_snapshot: Path | None = Field(
        default=None,
        description="""
            Snapshot directory the last write saved. Required for a write once
            production holds merged rows; the write is refused if they have changed.
        """,
    )
    text_answers: Path | None = Field(
        default=None,
        description="""
            A text_questions.csv file an earlier run wrote, with answers filled in as
            yes or no. Questions left unanswered are reported as problems.
        """,
    )
    deciding_reviewer: str | None = Field(
        default=None,
        description="""
            Classification reviewer whose answer settles any field on which reviewers
            disagree. Each settled disagreement is listed as a warning.
        """,
    )
    staff_alias: dict[str, str] = Field(
        default={},
        description="""
            Extraction reviewer names that differ from their Staff name, given as
            'Reviewer=Staff Name'. Repeat for each person.
        """,
    )
    airtable_base_id: str = Field(
        default=DEFAULT_AIRTABLE_BASE_ID,
        description="Airtable base holding every table below",
    )
    risks_table: str = Field(
        default=DEFAULT_RISKS_TABLE,
        description="Table holding the new papers' risks",
    )
    reviews_table: str = Field(
        default=DEFAULT_REVIEWS_TABLE,
        description="Table holding classification review rows",
    )
    screening_table: str = Field(
        default=DEFAULT_SCREENING_TABLE,
        description="Table holding the new papers' bibliographic details",
    )
    screening_view: str = Field(
        default=DEFAULT_SCREENING_VIEW,
        description="View of the screening table listing the papers to copy",
    )
    extractions_table: str = Field(
        default=DEFAULT_EXTRACTIONS_TABLE,
        description="Table assigning each new paper its QuickRef",
    )
    documents_table: str = Field(
        default=DEFAULT_DOCUMENTS_TABLE,
        description="Production table of papers",
    )
    staff_table: str = Field(
        default=DEFAULT_STAFF_TABLE,
        description="Table of people who can be credited as extractors",
    )
    production_risks_table: str = Field(
        default=DEFAULT_PRODUCTION_RISKS_TABLE,
        description="Production table of risks",
    )
    causal_taxonomy_table: str = Field(
        default=DEFAULT_CAUSAL_TAXONOMY_TABLE,
        description="Table of causal taxonomy values that risks link to",
    )
    domain_taxonomy_table: str = Field(
        default=DEFAULT_DOMAIN_TAXONOMY_TABLE,
        description="Table of domains and subdomains that risks link to",
    )
    airtable_timeout: float = Field(
        default=DEFAULT_AIRTABLE_TIMEOUT,
        description="Timeout in seconds for a single Airtable request",
    )
    log_path: Path | None = Field(
        default=None,
        description="Append log output to the given path",
    )
    apply_to_base: str | None = Field(
        default=None,
        description="""
            Write the plan to Airtable. Give the ID of the base it is read from, as a
            check that it is the base you mean to change. Refuses if any paper is
            blocked.
        """,
    )
    ready_only: bool = Field(
        default=False,
        description="""
            With --apply-to-base, write only the ready papers rather than refusing
            while any paper is blocked
        """,
    )
