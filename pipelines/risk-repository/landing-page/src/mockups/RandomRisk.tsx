import { useState } from "preact/hooks";
import { DOMAIN_COLORS, type Model, tint } from "./shared";

export function RandomRisk({ model }: { model: Model }) {
  const candidates = model.risks.filter(
    (risk) => risk.entry.description && risk.entry.subdomain_code,
  );
  const [index, setIndex] = useState(() =>
    Math.floor(Math.random() * candidates.length),
  );
  const risk = candidates[index];
  const { entry, document, groups } = risk;
  const color = DOMAIN_COLORS[entry.domain_code ?? "1"];
  const code = entry.subdomain_code ?? "";

  return (
    <div class="mk-card mk-random" style={{ borderTopColor: color }}>
      <p class="mk-strong">
        One of {model.risks.length.toLocaleString()} risks in the repository
      </p>
      {groups.length > 0 && (
        <p>{groups.map((group) => group.name).join(" › ")}</p>
      )}
      <h3>{entry.name}</h3>
      <p>{entry.description}</p>
      <div class="mk-chips">
        <span class="mk-domain-chip" style={{ background: tint(color, 0.2) }}>
          {code} {model.names.get(code)}
        </span>
        {[entry.entity, entry.intent, entry.timing]
          .filter((value) => value !== null)
          .map((value) => (
            <span class="mk-domain-chip" key={value}>
              {value}
            </span>
          ))}
      </div>
      <p>
        From <strong>{document.ref}</strong>, {document.title}
      </p>
      <button
        type="button"
        class="rr-button"
        onClick={() => setIndex(Math.floor(Math.random() * candidates.length))}
      >
        Show another risk
      </button>
    </div>
  );
}
