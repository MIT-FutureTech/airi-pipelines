import { useState } from "preact/hooks";
import type { CausalAxis } from "./data";
import { highlight } from "./highlight";
import {
  type CausalKey,
  causalChange,
  type Filters,
  type Risk,
} from "./search";
import { useDefine } from "./Tooltip";
import {
  causalDescription,
  type DomainTerm,
  shortTermLabel,
  termLabel,
} from "./taxonomy";

const LONG_DESCRIPTION = 320;

const CAUSES: { key: CausalKey; other: string }[] = [
  { key: "entity", other: "Other entity" },
  { key: "intent", other: "Other intent" },
  { key: "timing", other: "Other timing" },
];

interface RiskCardProps {
  risk: Risk;
  terms: Map<string, DomainTerm>;
  causalTaxonomy: CausalAxis[];
  searchTerms: string[];
  onFilter: (change: Partial<Filters>) => void;
}

export function RiskCard({
  risk,
  terms,
  causalTaxonomy,
  searchTerms,
  onFilter,
}: RiskCardProps) {
  const { entry, document, groups } = risk;
  const define = useDefine();
  const [expanded, setExpanded] = useState(false);
  const subdomain =
    entry.subdomain_code === null ? null : terms.get(entry.subdomain_code);
  const domainClass =
    entry.domain_code === null
      ? "rr-domain-none"
      : `rr-domain-${entry.domain_code}`;
  const long = (entry.description?.length ?? 0) > LONG_DESCRIPTION;
  const mark = (text: string) => highlight(text, searchTerms);
  return (
    <article class={`rr-card ${domainClass}`}>
      {groups.length > 0 && (
        <p class="rr-card-path">
          {mark(groups.map((group) => group.name).join(" › "))}
        </p>
      )}
      <h4 class="rr-card-name">{mark(entry.name)}</h4>
      {entry.description && (
        <div class="rr-card-description">
          <p class={long && !expanded ? "rr-clamp" : undefined}>
            {mark(entry.description)}
          </p>
          {long && (
            <button
              type="button"
              class="rr-link"
              aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}
            >
              {expanded ? "Show less" : "Show more"}
            </button>
          )}
        </div>
      )}
      <ul class="rr-tags" aria-label="Classification">
        {subdomain !== undefined && subdomain !== null && (
          <li>
            <button
              type="button"
              class="rr-tag rr-tag-domain"
              onClick={() => onFilter({ domain: subdomain.code })}
              {...define(termLabel(subdomain), subdomain.description)}
            >
              {shortTermLabel(subdomain)}
            </button>
          </li>
        )}
        {CAUSES.map(({ key, other }) => {
          const value = entry[key];
          return (
            value !== null && (
              <li key={key}>
                <button
                  type="button"
                  class="rr-tag"
                  onClick={() => onFilter(causalChange(key, value))}
                  {...define(
                    value === "Other" ? other : value,
                    causalDescription(causalTaxonomy, key, value),
                  )}
                >
                  {value === "Other" ? other : value}
                </button>
              </li>
            )
          );
        })}
      </ul>
      <p class="rr-card-source">
        Source:{" "}
        {document.url === null ? (
          <cite>{mark(document.title)}</cite>
        ) : (
          <a href={document.url} target="_blank" rel="noopener">
            <cite>{mark(document.title)}</cite>
          </a>
        )}{" "}
        ({document.authors}, {document.year})
      </p>
    </article>
  );
}
