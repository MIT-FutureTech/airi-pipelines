import { useState } from "preact/hooks";
import type { Model } from "./shared";

export function Coverage({ model }: { model: Model }) {
  const [openCode, setOpenCode] = useState<string | null>(null);
  const { data, risks } = model;
  const total = data.documents.length;
  const rows = data.domain_taxonomy
    .flatMap((domain) => domain.subdomains)
    .filter((subdomain) => !subdomain.code.endsWith(".X"))
    .map((subdomain) => {
      const papers = [
        ...new Map(
          risks
            .filter((r) => r.entry.subdomain_code === subdomain.code)
            .map((r) => [r.document.id, r.document]),
        ).values(),
      ];
      return { subdomain, papers };
    })
    .sort((a, b) => b.papers.length - a.papers.length);
  const most = rows[0].papers.length;

  return (
    <div class="mk-card">
      <h3>Which risks do frameworks agree on?</h3>
      <p>
        How many of the {total} frameworks mention each subdomain. Click a row
        to see which frameworks.
      </p>
      <div class="mk-meters">
        {rows.map(({ subdomain, papers }) => (
          <div key={subdomain.code}>
            <button
              type="button"
              class="mk-meter"
              onClick={() =>
                setOpenCode(openCode === subdomain.code ? null : subdomain.code)
              }
            >
              <span class="mk-meter-name">
                {subdomain.code} {subdomain.name}
              </span>
              <span class="mk-meter-track">
                <span
                  class="mk-meter-fill"
                  style={{ width: `${(100 * papers.length) / most}%` }}
                />
              </span>
              <span class="mk-meter-figure">
                {papers.length} of {total}
              </span>
            </button>
            {openCode === subdomain.code && (
              <p class="mk-paper-list">
                {papers.map((paper) => paper.ref).join(", ")}
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
