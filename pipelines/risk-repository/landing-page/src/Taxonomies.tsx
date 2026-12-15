import { useState } from "preact/hooks";
import type { CausalAxis, Domain, Subdomain } from "./data";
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
  return <DomainList taxonomy={state.data.domain_taxonomy} />;
}

function DomainList({ taxonomy }: { taxonomy: Domain[] }) {
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const terms = domainTerms(taxonomy);
  const codes = taxonomy.flatMap((domain) =>
    namedSubdomains(domain).map((subdomain) => subdomain.code),
  );
  const allOpen = codes.every((code) => open.has(code));
  const [left, right] = balancedHalves(taxonomy);

  function toggle(code: string, isOpen: boolean) {
    setOpen((current) => {
      const next = new Set(current);
      if (isOpen) {
        next.add(code);
      } else {
        next.delete(code);
      }
      return next;
    });
  }

  const card = (domain: Domain) => {
    const description = terms.get(domain.code)?.description;
    if (description === undefined) {
      throw new Error(`Domain ${domain.code} has no description`);
    }
    return (
      <DomainCard
        key={domain.code}
        domain={domain}
        description={description}
        open={open}
        onToggle={toggle}
      />
    );
  };

  return (
    <div class="rr-domains">
      <button
        type="button"
        class="rr-link"
        onClick={() => setOpen(allOpen ? new Set() : new Set(codes))}
      >
        {allOpen ? "Hide all definitions" : "Show all definitions"}
      </button>
      <div class="rr-domain-columns">
        <div class="rr-domain-column">{left.map(card)}</div>
        <div class="rr-domain-column">{right.map(card)}</div>
      </div>
    </div>
  );
}

interface DomainCardProps {
  domain: Domain;
  description: string;
  open: ReadonlySet<string>;
  onToggle: (code: string, isOpen: boolean) => void;
}

function DomainCard({ domain, description, open, onToggle }: DomainCardProps) {
  return (
    <div class={`rr-domain-card rr-domain-${domain.code}`}>
      <h4>
        {domain.code}. {domain.name}
      </h4>
      <p>{description}</p>
      {namedSubdomains(domain).map((subdomain) => (
        <details
          key={subdomain.code}
          open={open.has(subdomain.code)}
          onToggle={(event) =>
            onToggle(subdomain.code, event.currentTarget.open)
          }
        >
          <summary>
            <span>
              <span class="rr-row-code">{subdomain.code}</span> {subdomain.name}
            </span>
          </summary>
          <p>{subdomain.description}</p>
        </details>
      ))}
    </div>
  );
}

function namedSubdomains(domain: Domain): Subdomain[] {
  return domain.subdomains.filter(
    (subdomain) => !subdomain.code.endsWith(".X"),
  );
}

/** Split the domains, in order, into two columns of about equal length. */
function balancedHalves(taxonomy: Domain[]): [Domain[], Domain[]] {
  const lengths = taxonomy.map((domain) => 2 + namedSubdomains(domain).length);
  const total = lengths.reduce((sum, length) => sum + length, 0);
  let split = 0;
  let before = 0;
  for (const [index, length] of lengths.entries()) {
    if (
      Math.abs(total - 2 * (before + length)) > Math.abs(total - 2 * before)
    ) {
      break;
    }
    before += length;
    split = index + 1;
  }
  return [taxonomy.slice(0, split), taxonomy.slice(split)];
}

function LoadStatus({ failed }: { failed: boolean }) {
  return (
    <p class="rr-status">
      {failed ? "Sorry, the taxonomy could not be loaded." : "Loading…"}
    </p>
  );
}
