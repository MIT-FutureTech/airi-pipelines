import { useMemo, useState } from "preact/hooks";
import { filterRisks, NO_FILTERS, type Risk, toWords } from "../search";
import { DOMAIN_COLORS, ExampleList, type Model } from "./shared";

const TOPICS = [
  "deepfakes",
  "jobs",
  "elections",
  "children",
  "agents",
  "surveillance",
  "bias",
  "bioweapons",
];

function nameMatches(risk: Risk, terms: string[]): boolean {
  const words = toWords(risk.entry.name);
  return terms.every((term) => words.some((word) => word.startsWith(term)));
}

export function SearchFrontDoor({ model }: { model: Model }) {
  const [query, setQuery] = useState("");
  const terms = toWords(query);
  const results = useMemo(() => {
    const matches = filterRisks(model.risks, { ...NO_FILTERS, query });
    return [
      ...matches.filter((risk) => nameMatches(risk, terms)),
      ...matches.filter((risk) => !nameMatches(risk, terms)),
    ];
  }, [model, query]);
  const byDomain = model.data.domain_taxonomy
    .map((domain) => ({
      domain,
      count: results.filter((r) => r.entry.domain_code === domain.code).length,
    }))
    .filter(({ count }) => count > 0)
    .sort((a, b) => b.count - a.count);

  return (
    <div class="mk-card">
      <label class="mk-big-search">
        <span class="mk-strong">Which AI risks are you curious about?</span>
        <input
          type="search"
          value={query}
          placeholder="Try a topic, like deepfakes or jobs"
          onInput={(event) => setQuery(event.currentTarget.value)}
        />
      </label>
      <div class="mk-chips">
        {TOPICS.map((topic) => (
          <button
            type="button"
            key={topic}
            class="mk-chip"
            onClick={() => setQuery(topic)}
          >
            {topic}
          </button>
        ))}
      </div>
      {terms.length > 0 && (
        <div>
          <p class="mk-strong">
            {results.length.toLocaleString()} risks from{" "}
            {new Set(results.map((r) => r.document.id)).size} frameworks mention
            “{query}”
          </p>
          <div class="mk-chips">
            {byDomain.map(({ domain, count }) => (
              <span class="mk-domain-chip" key={domain.code}>
                <span
                  class="mk-dot"
                  style={{ background: DOMAIN_COLORS[domain.code] }}
                />
                {domain.name} <strong>{count}</strong>
              </span>
            ))}
          </div>
          <ExampleList risks={results.slice(0, 5)} terms={terms} />
          {results.length > 5 && (
            <a class="mk-see-all" href="#see-all">
              See all {results.length.toLocaleString()} matching risks →
            </a>
          )}
        </div>
      )}
    </div>
  );
}
