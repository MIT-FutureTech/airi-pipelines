import { useMemo, useState } from "preact/hooks";
import { filterRisks, NO_FILTERS, toWords } from "../search";
import { causalRows, domainRows, type Tile, type TileRow } from "./maps";
import { ResultsPanel } from "./ResultsPanel";
import { rankByName, SearchBox } from "./Separate";
import type { Model } from "./shared";

/** At most one tile chosen in each group: one subdomain, one value per axis. */
type Chosen = Record<string, Tile>;

export function Combined({ model }: { model: Model }) {
  const domains = useMemo(() => domainRows(model), [model]);
  const causes = useMemo(() => causalRows(model), [model]);
  const [query, setQuery] = useState("");
  const [chosen, setChosen] = useState<Chosen>({});
  const terms = toWords(query);

  const results = useMemo(() => {
    const groups = Object.values(chosen).map(
      (tile) => new Set(tile.risks.map((risk) => risk.entry.id)),
    );
    const searched = filterRisks(model.risks, { ...NO_FILTERS, query });
    const filtered =
      groups.length === 0
        ? searched
        : searched.filter((risk) =>
            groups.every((group) => group.has(risk.entry.id)),
          );
    return rankByName(filtered, terms);
  }, [model, query, chosen]);

  function choose(group: string, tile: Tile) {
    const next = { ...chosen };
    if (next[group]?.key === tile.key) {
      delete next[group];
    } else {
      next[group] = tile;
    }
    setChosen(next);
    if (window.matchMedia("(max-width: 900px)").matches) {
      requestAnimationFrame(() =>
        document
          .getElementById("combined-results")
          ?.scrollIntoView({ block: "start", behavior: "smooth" }),
      );
    }
  }

  function remove(group: string) {
    const next = { ...chosen };
    delete next[group];
    setChosen(next);
  }

  const chosenTiles = Object.entries(chosen);
  const onlySubdomain =
    chosenTiles.length === 1 && chosenTiles[0][0] === "domain" && !query.trim()
      ? chosenTiles[0][1]
      : null;
  const filtered = chosenTiles.length > 0 || terms.length > 0;

  function chips(rows: TileRow[], groupOf: (row: TileRow) => string) {
    return rows.map((row) => (
      <div class="mk-compact-row" key={row.key}>
        <p class="mk-strong">
          {row.swatch && (
            <span class="mk-dot" style={{ background: row.swatch }} />
          )}
          {row.title}
        </p>
        <div class="mk-chips">
          {row.tiles.map((tile) => {
            const group = groupOf(row);
            const active = chosen[group]?.key === tile.key;
            return (
              <button
                type="button"
                key={tile.key}
                class="mk-filter-chip"
                style={{
                  background: tile.background,
                  borderColor: active ? tile.outline : "transparent",
                }}
                aria-pressed={active}
                onClick={() => choose(group, tile)}
              >
                {tile.label} <strong>{tile.figure}</strong>
              </button>
            );
          })}
        </div>
      </div>
    ));
  }

  return (
    <div class="mk-card mk-combined">
      <div id="combined-filters" class="mk-combined-filters">
        <SearchBox query={query} onQuery={setQuery} />
        <h4>Domain</h4>
        {chips(domains, () => "domain")}
        <h4>Cause</h4>
        {chips(causes, (row) => row.key)}
      </div>
      <div id="combined-results" class="mk-combined-results">
        {filtered && (
          <div class="mk-chips">
            {terms.length > 0 && (
              <button
                type="button"
                class="mk-chip"
                onClick={() => setQuery("")}
              >
                “{query.trim()}” ×
              </button>
            )}
            {chosenTiles.map(([group, tile]) => (
              <button
                type="button"
                key={group}
                class="mk-chip"
                onClick={() => remove(group)}
              >
                {tile.title} ×
              </button>
            ))}
            <a class="mk-see-all mk-mobile-only" href="#combined-filters">
              ↑ Change filters
            </a>
          </div>
        )}
        <ResultsPanel
          key={`${query}|${chosenTiles.map(([, tile]) => tile.key).join("|")}`}
          model={model}
          title={
            onlySubdomain?.title ?? (filtered ? "Matching risks" : "All risks")
          }
          definition={onlySubdomain?.definition}
          risks={results}
          terms={terms}
          spread={terms.length === 0}
        />
      </div>
    </div>
  );
}
