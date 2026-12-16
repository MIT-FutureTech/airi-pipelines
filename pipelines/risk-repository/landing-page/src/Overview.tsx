import { useMemo, useState } from "preact/hooks";
import type { CausalAxis, Domain } from "./data";
import {
  causalChange,
  causalKey,
  countBySubdomainAndCause,
  type Filters,
  filterRisks,
  isFullyClassified,
  NOT_CODED,
  type Risk,
} from "./search";
import { useDefine } from "./Tooltip";
import { axisQuestion, type DomainTerm, termLabel } from "./taxonomy";
import { UnclassifiedToggle } from "./UnclassifiedToggle";

interface OverviewProps {
  risks: Risk[];
  showUnclassified: boolean;
  onToggleUnclassified: () => void;
  filters: Filters;
  causalTaxonomy: CausalAxis[];
  domainTaxonomy: Domain[];
  terms: Map<string, DomainTerm>;
  onOpen: (change: Partial<Filters>) => void;
  onClear: () => void;
}

/** Every subdomain against the values of one causal factor. */
export function Overview({
  risks,
  showUnclassified,
  onToggleUnclassified,
  filters,
  causalTaxonomy,
  domainTaxonomy,
  terms,
  onOpen,
  onClear,
}: OverviewProps) {
  const [axisName, setAxisName] = useState("Entity");
  const axis = causalTaxonomy.find((candidate) => candidate.name === axisName);
  if (axis === undefined) {
    throw new Error(`Unknown causal axis: ${axisName}`);
  }
  const key = causalKey(axis.name);
  const pool = useMemo(
    () => (showUnclassified ? risks : risks.filter(isFullyClassified)),
    [risks, showUnclassified],
  );
  const counts = useMemo(
    () => countBySubdomainAndCause(pool, filters, key),
    [pool, filters, key],
  );
  const unclassifiedMatches = useMemo(
    () =>
      filterRisks(risks, {
        ...filters,
        ...causalChange(key, null),
        domain: null,
      }).filter((risk) => !isFullyClassified(risk)).length,
    [risks, filters, key],
  );
  const values: (string | null)[] = [
    ...axis.values.map((value) => value.name),
    ...(showUnclassified ? [null] : []),
  ];
  const most = Math.max(
    1,
    ...[...counts.values()].flatMap((row) => [...row.values()]),
  );
  const filtered =
    filters.query !== "" ||
    causalTaxonomy.some((other) => {
      const otherKey = causalKey(other.name);
      return otherKey !== key && filters[otherKey] !== null;
    });

  const groups = [
    ...domainTaxonomy.map((domain) => ({
      code: domain.code,
      style: `rr-domain-${domain.code}`,
      rows: domain.subdomains.map((subdomain) => subdomain.code),
    })),
    ...(showUnclassified
      ? [{ code: NOT_CODED, style: "rr-domain-none", rows: [NOT_CODED] }]
      : []),
  ];

  return (
    <div class="rr-overview">
      <p class="rr-overview-intro">
        Each row is a subdomain. The columns count its risks by one causal
        factor, which you can switch above them. Darker cells hold more risks.
        Select a number to see those risks.
      </p>
      {filtered && (
        <p class="rr-overview-intro">
          The counts include only risks that match your search and filters.{" "}
          <button type="button" class="rr-link" onClick={onClear}>
            Clear them
          </button>
        </p>
      )}
      <UnclassifiedToggle
        count={unclassifiedMatches}
        shown={showUnclassified}
        onToggle={onToggleUnclassified}
      />
      <div class="rr-table-scroll">
        <table
          class="rr-matrix"
          style={{ "--rr-matrix-columns": values.length }}
        >
          <caption class="rr-visually-hidden">
            Risks in each subdomain by {axis.name.toLowerCase()}
          </caption>
          <thead>
            <tr class="rr-matrix-axis">
              <td />
              <td colSpan={values.length}>
                <fieldset class="rr-axis-switch">
                  <legend>Causal factor</legend>
                  {causalTaxonomy.map((candidate) => (
                    <button
                      key={candidate.name}
                      type="button"
                      class="rr-chip"
                      aria-pressed={candidate.name === axis.name}
                      onClick={() => setAxisName(candidate.name)}
                    >
                      {candidate.name}
                    </button>
                  ))}
                </fieldset>
                <p>{axisQuestion(axis)}</p>
              </td>
              <td />
            </tr>
            <tr>
              <th scope="col">Subdomain</th>
              {values.map((value) => (
                <ValueHeading
                  key={value ?? "not-coded"}
                  axis={axis}
                  value={value}
                />
              ))}
              <th scope="col">Total</th>
            </tr>
          </thead>
          {groups.map((group) => {
            const domain = terms.get(group.code);
            return (
              <tbody key={group.code} class={group.style}>
                {group.code !== NOT_CODED && domain !== undefined && (
                  <tr class="rr-matrix-domain">
                    <th scope="colgroup" colSpan={values.length + 2}>
                      {termLabel(domain)}
                    </th>
                  </tr>
                )}
                {group.rows.map((code) => (
                  <MatrixRow
                    key={code}
                    term={terms.get(code)}
                    counts={counts.get(code) ?? new Map()}
                    values={values}
                    most={most}
                    onOpen={(value) =>
                      onOpen(
                        value === undefined
                          ? { domain: code }
                          : { domain: code, ...causalChange(key, value) },
                      )
                    }
                  />
                ))}
              </tbody>
            );
          })}
        </table>
      </div>
    </div>
  );
}

function ValueHeading({
  axis,
  value,
}: {
  axis: CausalAxis;
  value: string | null;
}) {
  const define = useDefine();
  if (value === null) {
    return (
      <th scope="col" class="rr-matrix-value">
        Not coded
      </th>
    );
  }
  const description = axis.values.find((v) => v.name === value)?.description;
  return (
    <th scope="col" class="rr-matrix-value">
      <span
        class="rr-help"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: focus shows the value's definition
        tabIndex={0}
        {...define(`${axis.name}: ${value}`, description ?? "")}
      >
        {value}
      </span>
    </th>
  );
}

interface MatrixRowProps {
  term: DomainTerm | undefined;
  counts: Map<string | null, number>;
  values: (string | null)[];
  most: number;
  /** Open the row's risks, or only those with one causal value. */
  onOpen: (value?: string) => void;
}

function MatrixRow({ term, counts, values, most, onOpen }: MatrixRowProps) {
  const define = useDefine();
  if (term === undefined) {
    throw new Error("A matrix row has no term");
  }
  const total = [...counts.values()].reduce((sum, count) => sum + count, 0);
  const name = term.code.endsWith(".X")
    ? `${term.code} Not elsewhere classified`
    : termLabel(term);
  return (
    <tr>
      <th scope="row">
        <button
          type="button"
          class="rr-matrix-name"
          onClick={() => onOpen()}
          {...define(termLabel(term), term.description)}
        >
          {name}
          <span class="rr-matrix-name-total">
            {total.toLocaleString()} {total === 1 ? "risk" : "risks"}
          </span>
        </button>
      </th>
      {values.map((value) => {
        const count = counts.get(value) ?? 0;
        const share = count / most;
        return (
          <td
            key={value ?? "not-coded"}
            class={share > 0.45 ? "rr-cell-dark" : undefined}
            style={
              count > 0
                ? {
                    background: `rgb(163 32 53 / ${(0.06 + share * 0.84).toFixed(2)})`,
                  }
                : undefined
            }
          >
            {count > 0 && value !== null ? (
              <button type="button" onClick={() => onOpen(value)}>
                {count.toLocaleString()}
              </button>
            ) : (
              count > 0 && count.toLocaleString()
            )}
          </td>
        );
      })}
      <td class="rr-matrix-total">{total.toLocaleString()}</td>
    </tr>
  );
}
