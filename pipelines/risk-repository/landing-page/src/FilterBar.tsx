import type { CausalAxis, Domain } from "./data";
import { causalChange, causalKey, type Filters, NO_FILTERS } from "./search";

interface FilterBarProps {
  filters: Filters;
  causalTaxonomy: CausalAxis[];
  domainTaxonomy: Domain[];
  onChange: (change: Partial<Filters>) => void;
  onClear: () => void;
}

export function FilterBar({
  filters,
  causalTaxonomy,
  domainTaxonomy,
  onChange,
  onClear,
}: FilterBarProps) {
  const filtered = JSON.stringify(filters) !== JSON.stringify(NO_FILTERS);
  return (
    <div class="rr-filters">
      <label class="rr-search">
        <span class="rr-label">Search</span>
        <input
          type="search"
          class="rr-input"
          placeholder="For example: deepfakes, privacy, jobs"
          value={filters.query}
          onInput={(event) => onChange({ query: event.currentTarget.value })}
        />
      </label>
      <div class="rr-selects">
        <label>
          <span class="rr-label">Domain</span>
          <select
            class="rr-input"
            value={filters.domain ?? ""}
            onChange={(event) =>
              onChange({ domain: event.currentTarget.value || null })
            }
          >
            <option value="">Any domain</option>
            {domainTaxonomy.map((domain) => [
              <option key={domain.code} value={domain.code}>
                {domain.code}. {domain.name}
              </option>,
              ...domain.subdomains.map((subdomain) => (
                <option key={subdomain.code} value={subdomain.code}>
                  {" "}
                  {subdomain.code} {subdomain.name}
                </option>
              )),
            ])}
          </select>
        </label>
        {causalTaxonomy.map((axis) => {
          const key = causalKey(axis.name);
          return (
            <label key={axis.name}>
              <span class="rr-label">{axis.name}</span>
              <select
                class="rr-input"
                value={filters[key] ?? ""}
                onChange={(event) =>
                  onChange(causalChange(key, event.currentTarget.value || null))
                }
              >
                <option value="">Any {axis.name.toLowerCase()}</option>
                {axis.values.map((value) => (
                  <option key={value.name} value={value.name}>
                    {value.name}
                  </option>
                ))}
              </select>
            </label>
          );
        })}
      </div>
      {filtered && (
        <button type="button" class="rr-link" onClick={onClear}>
          Clear search and filters
        </button>
      )}
    </div>
  );
}
