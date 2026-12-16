import { useMemo, useRef, useState } from "preact/hooks";
import { DomainBreakdown } from "./DomainBreakdown";
import type { PageData } from "./data";
import { FilterPanel } from "./FilterPanel";
import { Overview } from "./Overview";
import { Pager } from "./Pager";
import { ResultsHeader } from "./ResultsHeader";
import { RiskCard } from "./RiskCard";
import { SearchBox } from "./SearchBox";
import {
  buildRisks,
  type Filters,
  filterRisks,
  isFullyClassified,
  NO_FILTERS,
  NOT_CODED,
  rankRisks,
  toWords,
} from "./search";
import { TooltipLayer } from "./Tooltip";
import { domainTerms } from "./taxonomy";
import { UnclassifiedToggle } from "./UnclassifiedToggle";
import { usePageData } from "./usePageData";

const PAGE_SIZE = 20;

export function Database({ dataUrl }: { dataUrl: string }) {
  const state = usePageData(dataUrl);
  if (state.status === "loading") {
    return <p class="rr-status">Loading the database…</p>;
  }
  if (state.status === "failed") {
    return <p class="rr-status">Sorry, the database could not be loaded.</p>;
  }
  return (
    <TooltipLayer>
      <DatabaseView data={state.data} />
    </TooltipLayer>
  );
}

function DatabaseView({ data }: { data: PageData }) {
  const risks = useMemo(() => buildRisks(data), [data]);
  const terms = useMemo(() => domainTerms(data.domain_taxonomy), [data]);
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [page, setPage] = useState(0);
  const [view, setView] = useState<"risks" | "overview">("risks");
  const [showUnclassified, setShowUnclassified] = useState(false);
  const top = useRef<HTMLDivElement>(null);
  const resultsTop = useRef<HTMLElement>(null);
  const classified = useMemo(() => risks.filter(isFullyClassified), [risks]);
  const pool = showUnclassified ? risks : classified;
  const results = useMemo(
    () => rankRisks(filterRisks(pool, filters), filters.query),
    [pool, filters],
  );
  const unclassifiedMatches = useMemo(
    () =>
      filterRisks(risks, filters).filter((risk) => !isFullyClassified(risk))
        .length,
    [risks, filters],
  );
  const documentCount = new Set(results.map((risk) => risk.document.id)).size;
  const searchTerms = toWords(filters.query);

  function changeFilters(change: Partial<Filters>) {
    setFilters({ ...filters, ...change });
    setPage(0);
  }

  function openFromOverview(change: Partial<Filters>) {
    changeFilters(change);
    setView("risks");
    top.current?.scrollIntoView({ block: "start" });
  }

  function toggleUnclassified() {
    if (showUnclassified && filters.domain === NOT_CODED) {
      changeFilters({ domain: null });
    }
    setShowUnclassified(!showUnclassified);
  }

  function turnPage(newPage: number) {
    setPage(newPage);
    resultsTop.current?.scrollIntoView({ block: "start" });
  }

  return (
    <div ref={top} class="rr-database">
      <div class="rr-views">
        <button
          type="button"
          class="rr-view"
          aria-pressed={view === "risks"}
          onClick={() => setView("risks")}
        >
          Browse risks
        </button>
        <button
          type="button"
          class="rr-view"
          aria-pressed={view === "overview"}
          onClick={() => setView("overview")}
        >
          Overview by cause
        </button>
      </div>
      <SearchBox
        query={filters.query}
        onSearch={(query) => changeFilters({ query })}
      />
      {view === "overview" && (
        <Overview
          risks={risks}
          showUnclassified={showUnclassified}
          onToggleUnclassified={toggleUnclassified}
          filters={filters}
          causalTaxonomy={data.causal_taxonomy}
          domainTaxonomy={data.domain_taxonomy}
          terms={terms}
          onOpen={openFromOverview}
          onClear={() => changeFilters(NO_FILTERS)}
        />
      )}
      <div class="rr-database-body" hidden={view !== "risks"}>
        <FilterPanel
          risks={pool}
          showUnclassified={showUnclassified}
          filters={filters}
          causalTaxonomy={data.causal_taxonomy}
          domainTaxonomy={data.domain_taxonomy}
          terms={terms}
          matchCount={results.length}
          onChange={changeFilters}
        />
        <section ref={resultsTop} class="rr-results" aria-label="Results">
          <ResultsHeader
            filters={filters}
            causalTaxonomy={data.causal_taxonomy}
            terms={terms}
            riskCount={results.length}
            documentCount={documentCount}
            onChange={changeFilters}
          />
          <UnclassifiedToggle
            count={unclassifiedMatches}
            shown={showUnclassified}
            onToggle={toggleUnclassified}
          />
          {filters.domain === null && (
            <DomainBreakdown
              results={results}
              domainTaxonomy={data.domain_taxonomy}
              onPick={(domain) => changeFilters({ domain })}
            />
          )}
          {results.length === 0 ? (
            <p class="rr-empty">
              No risks match. Try fewer words, or remove a filter.
            </p>
          ) : (
            <ol class="rr-list">
              {results
                .slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)
                .map((risk) => (
                  <li key={risk.entry.id}>
                    <RiskCard
                      risk={risk}
                      terms={terms}
                      causalTaxonomy={data.causal_taxonomy}
                      searchTerms={searchTerms}
                      onFilter={changeFilters}
                    />
                  </li>
                ))}
            </ol>
          )}
          <Pager
            page={page}
            pageSize={PAGE_SIZE}
            total={results.length}
            onPage={turnPage}
          />
        </section>
      </div>
    </div>
  );
}
