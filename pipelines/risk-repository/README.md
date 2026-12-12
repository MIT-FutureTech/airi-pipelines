# Risk Repository

This is the LLM pipeline for the
[AI Risk Repository](https://airisk.mit.edu/risks).
It screens academic papers for relevance, extracts individual AI risk
descriptions, and classifies those risks.

```mermaid
flowchart TD
    search([Scopus search for papers on AI risk])
    abstract[Abstract screening]
    full_text[Full-text screening]
    extract[Extraction]
    classify[Classification]
    merge[Merge into production tables]
    export[Export to a spreadsheet]

    search --> abstract
    abstract -->|human review| full_text
    full_text -->|human review| extract
    extract -->|human review| classify
    classify -->|human review| merge
    merge --> export
```

## Running

First, make sure you've done [the one-time setup instructions](/README.md#setup).

Then from this folder, run

```bash
uv run --env-file=../../.env -m risk_repository --output-dir output/ \
  --airtable-source-table "<table name>"
```

where `--airtable-source-table` is the name of the Airtable table containing
the input papers. Use `--help` to list the available options.

The pipeline reads papers from an Airtable table, but its stages save their
results as JSON files in the output folder. To run it on your own papers,
replace the functions that fetch records in
[`records.py`](src/risk_repository/records.py). The other commands, such as
`evaluate`, `merge` and `export`, are specialized for our Airtable base.

## Stages

The pipeline has four stages:

1. `screen_abstract`
2. `screen_full_text`
3. `extract`
4. `classify`

Each stage saves a JSON file per document in its own subfolder within the
output folder. By default, it skips documents it has already processed, but
you can change that with the `--force` flag.

Use the `--stages` argument to run a subset of stages. This way, each stage
can use its own settings.

### Abstract screening

The `screen_abstract` stage sends each paper's title and abstract to the LLM,
which checks them against the inclusion criteria and decides to include the
paper, exclude it, or mark it uncertain. Papers without an abstract are left
out. Included and uncertain papers go on to full-text screening.

Prompts: [`screen.py`](src/risk_repository/screen.py)

### Full-text screening

The `screen_full_text` stage converts each paper's PDF to text and sends it to
the LLM with the inclusion criteria. The LLM scores the paper by relevance,
which makes it easier for humans to review the borderline cases.

Prompts: [`screen.py`](src/risk_repository/screen.py)

### Extraction

The extract stage sends each paper to the LLM as a PDF. The LLM returns the
paper's taxonomy as a tree of risks, along with supporting quotes.

Prompts: [`extract.py`](src/risk_repository/extract.py)

### Classification

The classify stage classifies only the leaves of each tree. The ancestors are
included in the LLM's prompt as context.

Prompts: [`classify.py`](src/risk_repository/classify.py)

## Evaluation

The evaluator compares the pipeline output against manually curated ground
truth. It reports several metrics, including precision and recall.

To evaluate pipeline results against ground truth:

```bash
uv run --env-file=../../.env -m risk_repository.evaluate --results-dir output/ \
  --screening-ground-truth-table "<table name>" \
  --extraction-ground-truth-table "<table name>"
```

Use `--help` to list the available options.

## Human review

Humans review the output of each stage of the pipeline. The
[validator app](validator/README.md) is used for reviewing abstract screening
and classification results. Once a paper has completed the review process, it
proceeds to production.

## Publishing

### Merging into production

The pipeline is designed to write to staging tables so that the results can be
reviewed before they go into the production dataset. Once reviewers have
approved a set of risks, the merge planner works out the rows those papers
would add to the production `Documents` and `AI Risk Database` tables.

```bash
uv run --env-file=../../.env -m risk_repository.merge --output-dir output/merge/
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
uv run --env-file=../../.env -m risk_repository.restructure \
  --output-dir output/restructure/ \
  --published-sheet /path/to/published.csv
```

It writes `rows.csv`, `problems.csv`, and `evidence_differences.csv`, which
lists the risks whose evidence differs between Airtable and the published copy.

### Exporting to CSV

The export command writes the published database as a CSV file, which can be
converted to a Google spreadsheet.

```bash
uv run --env-file=../../.env -m risk_repository.export --output output/risks.csv
```

Use `--help` to list the available options.
