from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings

from risk_repository.merge.settings import (
    DEFAULT_CAUSAL_TAXONOMY_TABLE,
    DEFAULT_DOCUMENTS_TABLE,
    DEFAULT_DOMAIN_TAXONOMY_TABLE,
    DEFAULT_PRODUCTION_RISKS_TABLE,
)
from risk_repository.settings import DEFAULT_AIRTABLE_BASE_ID, DEFAULT_AIRTABLE_TIMEOUT


class ExportSettings(
    BaseSettings,
    cli_parse_args=True,
    cli_enforce_required=True,
    cli_kebab_case=True,
    cli_implicit_flags=True,
    cli_hide_none_type=True,
    cli_prog_name="export",
):
    """Write the published database, in its v5 columns, as a CSV file.

    Only documents marked Live are written, with their risks.
    """

    output: Path = Field(
        default=...,
        description="CSV file to write",
    )
    airtable_base_id: str = Field(
        default=DEFAULT_AIRTABLE_BASE_ID,
        description="Airtable base holding every table below",
    )
    documents_table: str = Field(
        default=DEFAULT_DOCUMENTS_TABLE,
        description="Production table of papers",
    )
    risks_table: str = Field(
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
