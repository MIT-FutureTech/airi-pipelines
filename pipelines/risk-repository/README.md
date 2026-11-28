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

## Merging into production

Once reviewers have approved a batch of papers' risks and classified them, the
merge planner works out the rows those papers would add to the production
`Documents` and `AI Risk Database` tables.

```bash
uv run --env-file=.env -m risk_repository.merge --output-dir output/merge/
```

It writes `documents.csv` and `risks.csv` with the planned rows, and
`problems.csv` with anything that needs a person's attention. A paper with a
blocking problem, such as a risk nobody has classified yet, is not ready to copy.
Use `--help` to list the available options.

Production's existing risks also need restructuring into the same tree, with a
parent link, a name, and a page for each evidence item. The restructure planner
works out those fields. It compares evidence with a CSV download of the published
database's data tab, which has a page per item:

```bash
uv run --env-file=.env -m risk_repository.restructure --output-dir output/restructure/ \
  --published-sheet /path/to/published.csv
```

It writes `rows.csv`, `problems.csv`, and `evidence_differences.csv`, which
lists the risks whose evidence differs between Airtable and the published copy.

Both commands only read from Airtable unless given `--apply-to-base` with the
ID of the base they read from. Then they also write their plan, provided no
paper is blocked. The merge command's `--ready-only` writes the ready papers
and skips the blocked ones instead. Rehearse on a copy of the base first. Restructure the
existing risks before merging new ones, so the table has one shape throughout.

## Publishing the database

The export command writes the published database in its v5 shape, as a CSV
file to import into the Sheet's `v5` tab. It reads production in its tree
shape, so run it after the restructure.

```bash
uv run --env-file=.env -m risk_repository.export --output output/risks-v5.csv
```

Use `--help` to list the available options.
