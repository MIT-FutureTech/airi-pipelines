# Risk Repository

This is the LLM pipeline for the [AI Risk Repository](https://airisk.mit.edu/).
It screens academic papers for relevance, extracts individual AI risk
descriptions, and classifies those risks.

## Running

First, make sure you've done [the one-time setup instructions](/README.md#setup).

Then from the root folder of the repository, run

```bash
uv run --env-file=.env -m risk_repository --output-dir output/
```

Use `--help` to list the available options.

All files within the `output/` folder are ignored by git by default.

## Evaluation

The evaluator compares the pipeline output against manually curated ground
truth. It reports several metrics, including precision and recall.

To evaluate pipeline results against ground truth:

```bash
uv run --env-file=.env -m risk_repository.evaluate --results-dir output/
```

Use `--help` to list the available options.

## Publishing

### Merging into production

The pipeline is designed to write to staging tables so that the results can be
reviewed before they go into the production dataset. Once reviewers have
approved a set of risks, the merge planner works out the rows those papers
would add to the production `Documents` and `AI Risk Database` tables.

```bash
uv run --env-file=.env -m risk_repository.merge --output-dir output/merge/
```

It writes `documents.csv` and `risks.csv` with the planned rows, and
`problems.csv` with anything that needs a person's attention. A paper with a
blocking problem, such as a risk nobody has classified yet, is not ready to copy.
Use `--help` to list the available options.

### Restructing

For the 2026 updates, we chose to restructure the risks to allow for trees of
any depth, rather than a fixed two-tier hierarchy. This required migrating the
production risks into the new tree structure. The restructure planner works out
the changes required.

```bash
uv run --env-file=.env -m risk_repository.restructure \
  --output-dir output/restructure/ \
  --published-sheet /path/to/published.csv
```

It writes `rows.csv`, `problems.csv`, and `evidence_differences.csv`, which
lists the risks whose evidence differs between Airtable and the published copy.

### Exporting to CSV

The export command writes the published database as a CSV file, which can be
converted to a Google spreadsheet.

```bash
uv run --env-file=.env -m risk_repository.export --output output/risks.csv
```

Use `--help` to list the available options.
