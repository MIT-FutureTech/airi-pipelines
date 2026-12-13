import { useState } from "preact/hooks";
import { causalKey } from "../search";
import { DOMAIN_COLORS, type Model, Peek, tint } from "./shared";

type Selection =
  | { kind: "subdomain"; code: string }
  | { kind: "cause"; axis: string; value: string };

export function TaxonomyMap({ model }: { model: Model }) {
  const [selected, setSelected] = useState<Selection | null>(null);
  const { data, risks, names, descriptions } = model;
  const total = risks.length;

  function peek() {
    if (selected === null) {
      return null;
    }
    if (selected.kind === "subdomain") {
      return (
        <Peek
          title={`${selected.code} ${names.get(selected.code)}`}
          definition={descriptions.get(selected.code) ?? null}
          risks={risks.filter((r) => r.entry.subdomain_code === selected.code)}
          onClose={() => setSelected(null)}
        />
      );
    }
    const key = causalKey(selected.axis);
    const axis = data.causal_taxonomy.find((a) => a.name === selected.axis);
    return (
      <Peek
        title={`${selected.axis}: ${selected.value}`}
        definition={
          axis?.values.find((v) => v.name === selected.value)?.description ??
          null
        }
        risks={risks.filter((r) => r.entry[key] === selected.value)}
        onClose={() => setSelected(null)}
      />
    );
  }

  return (
    <div class="mk-card">
      <h3>Domain Taxonomy</h3>
      <p>Seven domains and 24 subdomains. Click a box to see its risks.</p>
      <div class="mk-domains">
        {data.domain_taxonomy.map((domain) => {
          const color = DOMAIN_COLORS[domain.code];
          const count = risks.filter(
            (r) => r.entry.domain_code === domain.code,
          ).length;
          return (
            <div class="mk-domain-row" key={domain.code}>
              <div class="mk-domain-name">
                <span class="mk-swatch" style={{ background: color }} />
                <div>
                  <strong>
                    {domain.code}. {domain.name}
                  </strong>
                  <p>{count.toLocaleString()} risks</p>
                </div>
              </div>
              <div class="mk-tiles">
                {domain.subdomains
                  .filter((s) => !s.code.endsWith(".X"))
                  .map((subdomain) => {
                    const n = risks.filter(
                      (r) => r.entry.subdomain_code === subdomain.code,
                    ).length;
                    const active =
                      selected?.kind === "subdomain" &&
                      selected.code === subdomain.code;
                    return (
                      <button
                        type="button"
                        key={subdomain.code}
                        class={`mk-tile${active ? " mk-active" : ""}`}
                        style={{
                          background: tint(color, 0.18),
                          borderColor: active ? color : "transparent",
                        }}
                        onClick={() =>
                          setSelected(
                            active
                              ? null
                              : { kind: "subdomain", code: subdomain.code },
                          )
                        }
                      >
                        <span>{subdomain.name}</span>
                        <span class="mk-tile-count">{n}</span>
                      </button>
                    );
                  })}
              </div>
            </div>
          );
        })}
      </div>
      {selected?.kind === "subdomain" && peek()}

      <h3 class="mk-gap">Causal Taxonomy</h3>
      <p>Who or what caused the risk, whether on purpose, and when.</p>
      <div class="mk-causal">
        {data.causal_taxonomy.map((axis) => {
          const key = causalKey(axis.name);
          return (
            <div key={axis.name}>
              <strong>{axis.name}</strong>
              {axis.values.map((value) => {
                const n = risks.filter(
                  (r) => r.entry[key] === value.name,
                ).length;
                const active =
                  selected?.kind === "cause" &&
                  selected.axis === axis.name &&
                  selected.value === value.name;
                return (
                  <button
                    type="button"
                    key={value.name}
                    class={`mk-cause${active ? " mk-active" : ""}`}
                    onClick={() =>
                      setSelected(
                        active
                          ? null
                          : {
                              kind: "cause",
                              axis: axis.name,
                              value: value.name,
                            },
                      )
                    }
                  >
                    <span class="mk-cause-share">
                      {Math.round((100 * n) / total)}%
                    </span>
                    <span>
                      <strong>{value.name}</strong>
                      <span class="mk-cause-def">{value.description}</span>
                    </span>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>
      {selected?.kind === "cause" && peek()}
    </div>
  );
}
