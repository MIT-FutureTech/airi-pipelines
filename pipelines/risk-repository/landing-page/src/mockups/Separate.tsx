import { useMemo, useState } from "preact/hooks";
import { filterRisks, NO_FILTERS, type Risk, toWords } from "../search";
import { causalRows, domainRows, type TileRow } from "./maps";
import { ResultsPanel } from "./ResultsPanel";
import type { Model } from "./shared";

export const TOPICS = [
  "deepfakes",
  "jobs",
  "elections",
  "children",
  "agents",
  "surveillance",
  "bias",
  "bioweapons",
];

/** Risks whose own name matches come first. */
export function rankByName(risks: Risk[], terms: string[]): Risk[] {
  const inName = (risk: Risk) => {
    const words = toWords(risk.entry.name);
    return terms.every((term) => words.some((word) => word.startsWith(term)));
  };
  return [...risks.filter(inName), ...risks.filter((r) => !inName(r))];
}

export function SearchBox({
  query,
  onQuery,
}: {
  query: string;
  onQuery: (query: string) => void;
}) {
  return (
    <>
      <label class="mk-big-search">
        <span class="mk-strong">Which AI risks are you curious about?</span>
        <input
          type="search"
          value={query}
          placeholder="Try a topic, like deepfakes or jobs"
          onInput={(event) => onQuery(event.currentTarget.value)}
        />
      </label>
      <div class="mk-chips">
        {TOPICS.map((topic) => (
          <button
            type="button"
            key={topic}
            class="mk-chip"
            onClick={() => onQuery(topic)}
          >
            {topic}
          </button>
        ))}
      </div>
    </>
  );
}

function SearchWidget({ model }: { model: Model }) {
  const [query, setQuery] = useState("");
  const terms = toWords(query);
  const results = useMemo(
    () => rankByName(filterRisks(model.risks, { ...NO_FILTERS, query }), terms),
    [model, query],
  );
  return (
    <div class="mk-card">
      <SearchBox query={query} onQuery={setQuery} />
      {terms.length > 0 && (
        <ResultsPanel
          key={query}
          model={model}
          title={`Risks that mention “${query.trim()}”`}
          risks={results}
          terms={terms}
          onClose={() => setQuery("")}
        />
      )}
    </div>
  );
}

/** Rows of tiles; a tile's risks open in a panel right below its row. */
export function TileRows({ model, rows }: { model: Model; rows: TileRow[] }) {
  const [openKey, setOpenKey] = useState<string | null>(null);

  function toggle(key: string) {
    const next = openKey === key ? null : key;
    setOpenKey(next);
    if (next !== null) {
      requestAnimationFrame(() =>
        document
          .getElementById(`panel-${next}`)
          ?.scrollIntoView({ block: "nearest", behavior: "smooth" }),
      );
    }
  }

  return (
    <div class="mk-domains">
      {rows.map((row) => {
        const open = row.tiles.find((tile) => tile.key === openKey);
        return (
          <div key={row.key}>
            <div class="mk-domain-row">
              <div class="mk-domain-name">
                {row.swatch && (
                  <span class="mk-swatch" style={{ background: row.swatch }} />
                )}
                <div>
                  <strong>{row.title}</strong>
                  <p>{row.detail}</p>
                </div>
              </div>
              <div class="mk-tiles">
                {row.tiles.map((tile) => (
                  <button
                    type="button"
                    key={tile.key}
                    class="mk-tile"
                    style={{
                      background: tile.background,
                      borderColor:
                        tile.key === openKey ? tile.outline : "transparent",
                    }}
                    onClick={() => toggle(tile.key)}
                  >
                    <span>{tile.label}</span>
                    <span class="mk-tile-count">{tile.figure}</span>
                  </button>
                ))}
              </div>
            </div>
            {open && (
              <div id={`panel-${open.key}`} class="mk-row-panel">
                <ResultsPanel
                  key={open.key}
                  model={model}
                  title={open.title}
                  definition={open.definition}
                  risks={open.risks}
                  spread
                  onClose={() => setOpenKey(null)}
                />
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

export function Separate({ model }: { model: Model }) {
  const domains = useMemo(() => domainRows(model), [model]);
  const causes = useMemo(() => causalRows(model), [model]);
  return (
    <div class="mk-page-sim">
      <h3>AI Risk Database</h3>
      <p class="mk-filler">
        The page's existing text about the database stays here…
      </p>
      <SearchWidget model={model} />

      <h3>Causal Taxonomy of AI Risks</h3>
      <p class="mk-filler">
        The page's existing text about the causal taxonomy stays here…
      </p>
      <div class="mk-card">
        <TileRows model={model} rows={causes} />
      </div>

      <h3>Domain Taxonomy of AI Risks</h3>
      <p class="mk-filler">
        The page's existing text about the domain taxonomy stays here…
      </p>
      <div class="mk-card">
        <TileRows model={model} rows={domains} />
      </div>
    </div>
  );
}
