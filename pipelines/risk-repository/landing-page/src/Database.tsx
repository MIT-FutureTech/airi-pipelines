import { useMemo, useState } from "preact/hooks";
import type { PageData } from "./data";
import { FilterPanel } from "./FilterPanel";
import { ResultsHeader } from "./ResultsHeader";
import { RiskCard } from "./RiskCard";
import { SearchBox } from "./SearchBox";
import { buildRisks, type Filters, filterRisks, NO_FILTERS } from "./search";
import { domainTerms } from "./taxonomy";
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
  return <DatabaseView data={state.data} />;
}

function DatabaseView({ data }: { data: PageData }) {
  const risks = useMemo(() => buildRisks(data), [data]);
  const domainNames = useMemo(
    () =>
      new Map(
        data.domain_taxonomy.flatMap((domain) => [
          [domain.code, domain.name] as const,
          ...domain.subdomains.map(
            (subdomain) => [subdomain.code, subdomain.name] as const,
          ),
        ]),
      ),
    [data],
  );
  const terms = useMemo(() => domainTerms(data.domain_taxonomy), [data]);
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [shown, setShown] = useState(PAGE_SIZE);
  const results = useMemo(() => filterRisks(risks, filters), [risks, filters]);
  const documentCount = new Set(results.map((risk) => risk.document.id)).size;

  function changeFilters(change: Partial<Filters>) {
    setFilters({ ...filters, ...change });
    setShown(PAGE_SIZE);
  }

  return (
    <div class="rr-database">
      <SearchBox
        query={filters.query}
        onSearch={(query) => changeFilters({ query })}
      />
      <div class="rr-database-body">
        <FilterPanel
          risks={risks}
          filters={filters}
          causalTaxonomy={data.causal_taxonomy}
          domainTaxonomy={data.domain_taxonomy}
          matchCount={results.length}
          onChange={changeFilters}
        />
        <section class="rr-results" aria-label="Results">
          <ResultsHeader
            filters={filters}
            causalTaxonomy={data.causal_taxonomy}
            terms={terms}
            riskCount={results.length}
            documentCount={documentCount}
            onChange={changeFilters}
          />
          {results.length === 0 ? (
            <p class="rr-empty">
              No risks match. Try fewer words, or remove a filter.
            </p>
          ) : (
            <ol class="rr-list">
              {results.slice(0, shown).map((risk) => (
                <li key={risk.entry.id}>
                  <RiskCard
                    risk={risk}
                    domainNames={domainNames}
                    onFilter={changeFilters}
                  />
                </li>
              ))}
            </ol>
          )}
          {shown < results.length && (
            <button
              type="button"
              class="rr-button rr-more"
              onClick={() => setShown(shown + PAGE_SIZE)}
            >
              Show more risks ({(results.length - shown).toLocaleString()} left)
            </button>
          )}
        </section>
      </div>
    </div>
  );
}
