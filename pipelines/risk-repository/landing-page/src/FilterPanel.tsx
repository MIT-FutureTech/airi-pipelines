import { useMemo, useRef, useState } from "preact/hooks";
import type { CausalAxis, Domain, Subdomain } from "./data";
import {
  causalChange,
  causalKey,
  countByCause,
  countBySubdomain,
  type Filters,
  NOT_CODED,
  type Risk,
} from "./search";

interface FilterPanelProps {
  risks: Risk[];
  filters: Filters;
  causalTaxonomy: CausalAxis[];
  domainTaxonomy: Domain[];
  matchCount: number;
  onChange: (change: Partial<Filters>) => void;
}

export function FilterPanel({
  risks,
  filters,
  causalTaxonomy,
  domainTaxonomy,
  matchCount,
  onChange,
}: FilterPanelProps) {
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const subdomainCounts = useMemo(
    () => countBySubdomain(risks, filters),
    [risks, filters],
  );
  const widest = Math.max(1, ...subdomainCounts.values());
  const applied = [
    filters.entity,
    filters.intent,
    filters.timing,
    filters.domain,
  ].filter((value) => value !== null).length;

  function pickDomain(code: string) {
    onChange({ domain: filters.domain === code ? null : code });
  }

  function close() {
    setOpen(false);
    toggle.current?.scrollIntoView({ block: "start" });
  }

  return (
    <aside class="rr-panel" aria-label="Filters">
      <button
        ref={toggle}
        type="button"
        class="rr-panel-toggle"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        {applied === 0 ? "Filters" : `Filters (${applied} applied)`}
      </button>
      <div class="rr-panel-body" hidden={!open}>
        <h3 class="rr-panel-heading">Cause</h3>
        {causalTaxonomy.map((axis) => (
          <CausalFilter
            key={axis.name}
            axis={axis}
            risks={risks}
            filters={filters}
            onChange={onChange}
          />
        ))}
        <h3 class="rr-panel-heading">Domain</h3>
        {domainTaxonomy.map((domain) => (
          <div key={domain.code} class={`rr-domain-${domain.code}`}>
            <DomainRow
              code={domain.code}
              label={`${domain.code}. ${domain.name}`}
              count={domain.subdomains.reduce(
                (total, subdomain) =>
                  total + (subdomainCounts.get(subdomain.code) ?? 0),
                0,
              )}
              selected={filters.domain === domain.code}
              onPick={pickDomain}
            />
            {domain.subdomains.map((subdomain) => (
              <SubdomainRow
                key={subdomain.code}
                subdomain={subdomain}
                count={subdomainCounts.get(subdomain.code) ?? 0}
                widest={widest}
                selected={filters.domain === subdomain.code}
                onPick={pickDomain}
              />
            ))}
          </div>
        ))}
        <div class="rr-domain-none">
          <DomainRow
            code={NOT_CODED}
            label="Not coded by domain"
            count={subdomainCounts.get(NOT_CODED) ?? 0}
            selected={filters.domain === NOT_CODED}
            onPick={pickDomain}
          />
        </div>
        <button type="button" class="rr-button rr-panel-done" onClick={close}>
          Show {matchCount.toLocaleString()} risks
        </button>
      </div>
    </aside>
  );
}

interface CausalFilterProps {
  axis: CausalAxis;
  risks: Risk[];
  filters: Filters;
  onChange: (change: Partial<Filters>) => void;
}

function CausalFilter({ axis, risks, filters, onChange }: CausalFilterProps) {
  const key = causalKey(axis.name);
  const counts = useMemo(
    () => countByCause(risks, filters, key),
    [risks, filters, key],
  );
  return (
    <div class="rr-cause">
      <span class="rr-cause-name">{axis.name}</span>
      <div class="rr-cause-values">
        {axis.values.map((value) => {
          const selected = filters[key] === value.name;
          const count = counts.get(value.name) ?? 0;
          return (
            <button
              key={value.name}
              type="button"
              class="rr-chip"
              aria-pressed={selected}
              disabled={count === 0 && !selected}
              onClick={() =>
                onChange(causalChange(key, selected ? null : value.name))
              }
            >
              {value.name} <b>{count.toLocaleString()}</b>
            </button>
          );
        })}
      </div>
    </div>
  );
}

interface DomainRowProps {
  code: string;
  label: string;
  count: number;
  selected: boolean;
  onPick: (code: string) => void;
}

function DomainRow({ code, label, count, selected, onPick }: DomainRowProps) {
  return (
    <button
      type="button"
      class="rr-row rr-row-domain"
      aria-pressed={selected}
      onClick={() => onPick(code)}
    >
      <span class="rr-row-name">{label}</span>
      <span class="rr-row-count">{count.toLocaleString()}</span>
    </button>
  );
}

interface SubdomainRowProps {
  subdomain: Subdomain;
  count: number;
  widest: number;
  selected: boolean;
  onPick: (code: string) => void;
}

function SubdomainRow({
  subdomain,
  count,
  widest,
  selected,
  onPick,
}: SubdomainRowProps) {
  const name = subdomain.code.endsWith(".X")
    ? "Not elsewhere classified"
    : subdomain.name;
  return (
    <button
      type="button"
      class="rr-row"
      aria-pressed={selected}
      onClick={() => onPick(subdomain.code)}
    >
      <span class="rr-row-name">
        <span class="rr-row-code">{subdomain.code}</span> {name}
      </span>
      <span class="rr-row-bar" aria-hidden="true">
        <span style={{ width: `${(count / widest) * 100}%` }} />
      </span>
      <span class="rr-row-count">{count.toLocaleString()}</span>
    </button>
  );
}
