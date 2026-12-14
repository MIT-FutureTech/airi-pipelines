import { useState } from "preact/hooks";
import type { CausalAxis, Domain } from "./data";
import { TooltipLayer, useDefine } from "./Tooltip";
import { axisQuestion, domainTerms } from "./taxonomy";
import { usePageData } from "./usePageData";

export function CausalTaxonomy({ dataUrl }: { dataUrl: string }) {
  const state = usePageData(dataUrl);
  if (state.status !== "loaded") {
    return <LoadStatus failed={state.status === "failed"} />;
  }
  return (
    <TooltipLayer>
      <CausalTable taxonomy={state.data.causal_taxonomy} />
    </TooltipLayer>
  );
}

function CausalTable({ taxonomy }: { taxonomy: CausalAxis[] }) {
  const define = useDefine();
  return (
    <dl class="rr-causal">
      {taxonomy.map((axis) => (
        <div key={axis.name} class="rr-causal-axis">
          <dt>
            <b>{axis.name}</b>
            <span>{axisQuestion(axis)}</span>
          </dt>
          <dd>
            {axis.values.map((value) => (
              <button
                key={value.name}
                type="button"
                class="rr-chip"
                {...define(`${axis.name}: ${value.name}`, value.description)}
              >
                {value.name}
              </button>
            ))}
          </dd>
        </div>
      ))}
    </dl>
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
