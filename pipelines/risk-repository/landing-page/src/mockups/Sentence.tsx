import { useMemo, useState } from "preact/hooks";
import {
  causalChange,
  causalKey,
  type Filters,
  filterRisks,
  NO_FILTERS,
  type Risk,
  toWords,
} from "../search";
import { ResultsPanel } from "./ResultsPanel";
import { rankByName, TOPICS } from "./Separate";
import { DOMAIN_COLORS, type Model, UNCODED_COLOR } from "./shared";

/** How each causal choice reads in the sentence, keyed by axis and value. */
const PHRASES = new Map<string, Map<string, string>>([
  [
    "Entity",
    new Map([
      ["", "anyone"],
      ["Human", "humans"],
      ["AI", "AI systems"],
      ["Other", "unclear actors"],
    ]),
  ],
  [
    "Intent",
    new Map([
      ["", "intentionally or not"],
      ["Intentional", "intentionally"],
      ["Unintentional", "unintentionally"],
      ["Other", "with unclear intent"],
    ]),
  ],
  [
    "Timing",
    new Map([
      ["", "at any time"],
      ["Pre-deployment", "before deployment"],
      ["Post-deployment", "after deployment"],
      ["Other", "at an unclear time"],
    ]),
  ],
]);

function phrase(axis: string, value: string): string {
  return PHRASES.get(axis)?.get(value) ?? value;
}

export function Sentence({ model }: { model: Model }) {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const terms = toWords(filters.query);
  const results = useMemo(
    () => rankByName(filterRisks(model.risks, filters), terms),
    [model, filters],
  );
  const filtered = JSON.stringify(filters) !== JSON.stringify(NO_FILTERS);
  const subdomain = model.data.domain_taxonomy
    .flatMap((domain) => domain.subdomains)
    .find((s) => s.code === filters.domain);

  function change(update: Partial<Filters>) {
    setFilters({ ...filters, ...update });
  }

  return (
    <div class="mk-card">
      <p class="mk-sentence">
        Show risks about{" "}
        <input
          type="search"
          class="mk-slot mk-slot-input"
          value={filters.query}
          placeholder="any topic"
          aria-label="Topic"
          onInput={(event) => change({ query: event.currentTarget.value })}
        />{" "}
        in{" "}
        <select
          class="mk-slot"
          aria-label="Domain"
          value={filters.domain ?? ""}
          onChange={(event) =>
            change({ domain: event.currentTarget.value || null })
          }
        >
          <option value="">any domain</option>
          {model.data.domain_taxonomy.map((domain) => (
            <optgroup
              key={domain.code}
              label={`${domain.code}. ${domain.name}`}
            >
              <option value={domain.code}>all of {domain.name}</option>
              {domain.subdomains.map((s) => (
                <option key={s.code} value={s.code}>
                  {s.name}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
        , caused by{" "}
        {model.data.causal_taxonomy.map((axis, index) => {
          const key = causalKey(axis.name);
          return [
            index > 0 && ", ",
            <select
              key={axis.name}
              class="mk-slot"
              aria-label={axis.name}
              value={filters[key] ?? ""}
              onChange={(event) =>
                change(causalChange(key, event.currentTarget.value || null))
              }
            >
              <option value="">{phrase(axis.name, "")}</option>
              {axis.values.map((value) => (
                <option key={value.name} value={value.name}>
                  {phrase(axis.name, value.name)}
                </option>
              ))}
            </select>,
          ];
        })}
        .
      </p>
      <div class="mk-chips">
        {filters.query === "" &&
          TOPICS.map((topic) => (
            <button
              type="button"
              key={topic}
              class="mk-chip"
              onClick={() => change({ query: topic })}
            >
              {topic}
            </button>
          ))}
        {filtered && (
          <button
            type="button"
            class="mk-button-link"
            onClick={() => setFilters(NO_FILTERS)}
          >
            Start over
          </button>
        )}
      </div>
      <ResultsPanel
        key={JSON.stringify(filters)}
        model={model}
        title={
          subdomain
            ? `${subdomain.code} ${subdomain.name}`
            : filtered
              ? "Matching risks"
              : "All risks"
        }
        definition={subdomain?.description}
        risks={results}
        terms={terms}
        spread={terms.length === 0}
        bar={
          <DrillBar
            model={model}
            risks={results}
            domain={filters.domain}
            onPick={(code) => change({ domain: code })}
          />
        }
      />
    </div>
  );
}

/** Domains you can click into; inside a domain, its subdomains. */
function DrillBar({
  model,
  risks,
  domain,
  onPick,
}: {
  model: Model;
  risks: Risk[];
  domain: string | null;
  onPick: (code: string) => void;
}) {
  if (domain?.includes(".")) {
    return null;
  }
  const parts =
    domain === null
      ? [
          ...model.data.domain_taxonomy.map((d) => ({
            code: d.code as string | null,
            label: d.name,
            color: DOMAIN_COLORS[d.code],
            count: risks.filter((r) => r.entry.domain_code === d.code).length,
          })),
          {
            code: null,
            label: "Not coded",
            color: UNCODED_COLOR,
            count: risks.filter((r) => r.entry.domain_code === null).length,
          },
        ]
      : (model.data.domain_taxonomy
          .find((d) => d.code === domain)
          ?.subdomains.map((s) => ({
            code: s.code as string | null,
            label: s.name,
            color: DOMAIN_COLORS[domain],
            count: risks.filter((r) => r.entry.subdomain_code === s.code)
              .length,
          })) ?? []);
  const shown = parts.filter(({ count }) => count > 0);
  if (shown.length === 0) {
    return null;
  }
  const most = Math.max(...shown.map(({ count }) => count));
  return (
    <div class="mk-drill">
      <p class="mk-strong">
        {domain === null
          ? "By domain. Click one to narrow the results:"
          : "By subdomain. Click one to narrow further:"}
      </p>
      {shown.map(({ code, label, color, count }) => (
        <button
          type="button"
          key={label}
          class="mk-meter"
          disabled={code === null}
          onClick={() => code !== null && onPick(code)}
        >
          <span class="mk-meter-name">{label}</span>
          <span class="mk-meter-track">
            <span
              class="mk-meter-fill"
              style={{ width: `${(100 * count) / most}%`, background: color }}
            />
          </span>
          <span class="mk-meter-figure">{count.toLocaleString()}</span>
        </button>
      ))}
    </div>
  );
}
