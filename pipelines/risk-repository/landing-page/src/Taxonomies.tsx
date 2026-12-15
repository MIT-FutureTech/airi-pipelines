import { useState } from "preact/hooks";
import type { CausalAxis, Domain } from "./data";
import { axisQuestion, domainTerms } from "./taxonomy";
import { usePageData } from "./usePageData";

export function CausalTaxonomy({ dataUrl }: { dataUrl: string }) {
  const state = usePageData(dataUrl);
  if (state.status !== "loaded") {
    return <LoadStatus failed={state.status === "failed"} />;
  }
  return <CausalTable taxonomy={state.data.causal_taxonomy} />;
}

function CausalTable({ taxonomy }: { taxonomy: CausalAxis[] }) {
  return (
    <div class="rr-causal">
      {taxonomy.map((axis) => (
        <div key={axis.name} class="rr-causal-axis">
          <p class="rr-causal-name">
            <b>{axis.name}</b>
            <span>{axisQuestion(axis)}</span>
          </p>
          <dl class="rr-causal-values">
            {axis.values.map((value) => (
              <div key={value.name}>
                <dt>{value.name}</dt>
                <dd>{value.description}</dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
    </div>
  );
}

export function DomainTaxonomy({ dataUrl }: { dataUrl: string }) {
  const state = usePageData(dataUrl);
  if (state.status !== "loaded") {
    return <LoadStatus failed={state.status === "failed"} />;
  }
  return <DomainTiles taxonomy={state.data.domain_taxonomy} />;
}

function DomainTiles({ taxonomy }: { taxonomy: Domain[] }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const terms = domainTerms(taxonomy);
  const domain = taxonomy.find((candidate) => candidate.code === chosen);
  const named = (candidate: Domain) =>
    candidate.subdomains.filter((subdomain) => !subdomain.code.endsWith(".X"));
  return (
    <div class="rr-domains">
      <div class="rr-domain-tiles">
        {taxonomy.map((candidate) => (
          <button
            key={candidate.code}
            type="button"
            class={`rr-domain-tile rr-domain-${candidate.code}`}
            aria-pressed={candidate.code === chosen}
            onClick={() =>
              setChosen(candidate.code === chosen ? null : candidate.code)
            }
          >
            <b>
              {candidate.code}. {candidate.name}
            </b>
            <span>{named(candidate).length} subdomains</span>
          </button>
        ))}
      </div>
      {domain === undefined ? (
        <p class="rr-domains-hint">Select a domain to see its subdomains.</p>
      ) : (
        <div class={`rr-domain-detail rr-domain-${domain.code}`}>
          <h4>
            {domain.code}. {domain.name}
          </h4>
          <p>{terms.get(domain.code)?.description}</p>
          <dl>
            {named(domain).map((subdomain) => (
              <div key={subdomain.code}>
                <dt>
                  {subdomain.code} {subdomain.name}
                </dt>
                <dd>{subdomain.description}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </div>
  );
}

function LoadStatus({ failed }: { failed: boolean }) {
  return (
    <p class="rr-status">
      {failed ? "Sorry, the taxonomy could not be loaded." : "Loading…"}
    </p>
  );
}
