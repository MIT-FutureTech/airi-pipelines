import type { Domain } from "./data";
import { NOT_CODED, type Risk } from "./search";

interface DomainBreakdownProps {
  results: Risk[];
  domainTaxonomy: Domain[];
  onPick: (code: string) => void;
}

/** How the results split across domains. Choosing a domain narrows to it. */
export function DomainBreakdown({
  results,
  domainTaxonomy,
  onPick,
}: DomainBreakdownProps) {
  const counts = new Map<string, number>();
  for (const risk of results) {
    const code = risk.entry.domain_code ?? NOT_CODED;
    counts.set(code, (counts.get(code) ?? 0) + 1);
  }
  const parts = [
    ...domainTaxonomy.map((domain) => ({
      code: domain.code,
      name: domain.name,
      style: `rr-domain-${domain.code}`,
    })),
    { code: NOT_CODED, name: "Not coded", style: "rr-domain-none" },
  ]
    .map((part) => ({ ...part, count: counts.get(part.code) ?? 0 }))
    .filter((part) => part.count > 0);
  if (parts.length < 2) {
    return null;
  }
  return (
    <div class="rr-breakdown">
      <div class="rr-breakdown-bar" aria-hidden="true">
        {parts.map((part) => (
          <span
            key={part.code}
            class={part.style}
            style={{ flexGrow: part.count }}
          />
        ))}
      </div>
      <ul class="rr-breakdown-legend" aria-label="Results by domain">
        {parts.map((part) => (
          <li key={part.code} class={part.style}>
            <button
              type="button"
              class="rr-chip"
              onClick={() => onPick(part.code)}
            >
              {part.name} <b>{part.count.toLocaleString()}</b>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
