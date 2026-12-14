import { causalChange, type Filters, type Risk } from "./search";

interface RiskCardProps {
  risk: Risk;
  domainNames: Map<string, string>;
  onFilter: (change: Partial<Filters>) => void;
}

export function RiskCard({ risk, domainNames, onFilter }: RiskCardProps) {
  const { entry, document, groups } = risk;
  const domainCode = entry.subdomain_code ?? entry.domain_code;
  const causes = [
    { label: "Entity", value: entry.entity, key: "entity" },
    { label: "Intent", value: entry.intent, key: "intent" },
    { label: "Timing", value: entry.timing, key: "timing" },
  ] as const;
  return (
    <article class="rr-card">
      {groups.length > 0 && (
        <p class="rr-card-path">
          {groups.map((group) => group.name).join(" › ")}
        </p>
      )}
      <h3 class="rr-card-name">{entry.name}</h3>
      {entry.description && (
        <p class="rr-card-description">{entry.description}</p>
      )}
      <ul class="rr-tags">
        {domainCode !== null && (
          <li>
            <button
              type="button"
              class={`rr-tag rr-tag-domain rr-domain-${domainCode.split(".")[0]}`}
              title="Show risks in this domain"
              onClick={() => onFilter({ domain: domainCode })}
            >
              {domainCode} {domainNames.get(domainCode)}
            </button>
          </li>
        )}
        {causes.map(
          ({ label, value, key }) =>
            value !== null && (
              <li key={key}>
                <button
                  type="button"
                  class="rr-tag"
                  title={`Show risks with this ${label.toLowerCase()}`}
                  onClick={() => onFilter(causalChange(key, value))}
                >
                  {label}: {value}
                </button>
              </li>
            ),
        )}
      </ul>
      <p class="rr-card-source">
        <span class="rr-card-ref">{document.ref}</span> {document.title}
      </p>
    </article>
  );
}
