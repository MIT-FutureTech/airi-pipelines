import type { CausalAxis } from "./data";
import {
  type CausalKey,
  causalChange,
  causalKey,
  type Filters,
  NO_FILTERS,
} from "./search";
import { type DomainTerm, shortTermLabel, termLabel } from "./taxonomy";

interface ResultsHeaderProps {
  filters: Filters;
  causalTaxonomy: CausalAxis[];
  terms: Map<string, DomainTerm>;
  riskCount: number;
  documentCount: number;
  onChange: (change: Partial<Filters>) => void;
}

interface AppliedFilter {
  label: string;
  remove: Partial<Filters>;
}

export function ResultsHeader({
  filters,
  causalTaxonomy,
  terms,
  riskCount,
  documentCount,
  onChange,
}: ResultsHeaderProps) {
  const term = filters.domain === null ? null : terms.get(filters.domain);
  if (term === undefined) {
    throw new Error(`Unknown domain filter: ${filters.domain}`);
  }
  const applied: AppliedFilter[] = [];
  if (term !== null) {
    applied.push({ label: shortTermLabel(term), remove: { domain: null } });
  }
  for (const axis of causalTaxonomy) {
    const key: CausalKey = causalKey(axis.name);
    const value = filters[key];
    if (value !== null) {
      applied.push({
        label: `${axis.name}: ${value}`,
        remove: causalChange(key, null),
      });
    }
  }
  if (filters.query !== "") {
    applied.push({ label: `“${filters.query}”`, remove: { query: "" } });
  }

  let heading = "All risks";
  if (term !== null) {
    heading = termLabel(term);
  } else if (applied.length > 0) {
    heading = "Matching risks";
  }

  return (
    <header class="rr-results-header">
      {applied.length > 0 && (
        <div class="rr-applied">
          {applied.map(({ label, remove }) => (
            <button
              key={label}
              type="button"
              class="rr-chip rr-applied-chip"
              aria-label={`Remove filter ${label}`}
              onClick={() => onChange(remove)}
            >
              {label} <span aria-hidden="true">×</span>
            </button>
          ))}
          {applied.length > 1 && (
            <button
              type="button"
              class="rr-link"
              onClick={() => onChange(NO_FILTERS)}
            >
              Clear all
            </button>
          )}
        </div>
      )}
      <h3 class="rr-results-heading">{heading}</h3>
      {term !== null && <p class="rr-definition">{term.description}</p>}
      <p class="rr-count" aria-live="polite">
        <b>
          {riskCount.toLocaleString()} {riskCount === 1 ? "risk" : "risks"}
        </b>{" "}
        from {documentCount.toLocaleString()}{" "}
        {documentCount === 1 ? "document" : "documents"}
      </p>
    </header>
  );
}
