from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings

from risk_repository.settings import DEFAULT_AIRTABLE_BASE_ID, DEFAULT_AIRTABLE_TIMEOUT

DEFAULT_RISKS_TABLE = "AI Risk Database"


class RestructureSettings(
    BaseSettings,
    cli_parse_args=True,
    cli_enforce_required=True,
    cli_kebab_case=True,
    cli_implicit_flags=True,
    cli_hide_none_type=True,
    cli_prog_name="restructure",
):
    """Plan, and optionally apply, the tree fields for existing production risks."""

    output_dir: Path = Field(
        default=...,
        description="Directory to write the planned fields and problems to",
    )
    published_sheet: Path = Field(
        default=...,
        description="CSV download of the published database's data tab",
    )
    airtable_base_id: str = Field(
        default=DEFAULT_AIRTABLE_BASE_ID,
        description="Airtable base holding the production risks",
    )
    risks_table: str = Field(
        default=DEFAULT_RISKS_TABLE,
        description="Production table of risks",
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
