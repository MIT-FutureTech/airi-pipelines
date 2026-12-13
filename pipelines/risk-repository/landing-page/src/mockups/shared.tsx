import type { ComponentChildren } from "preact";
import type { PageData } from "../data";
import { buildRisks, type Risk, toWords } from "../search";

export const DOMAIN_COLORS: Record<string, string> = {
  "1": "#257de0",
  "2": "#f47230",
  "3": "#00b894",
  "4": "#f2a600",
  "5": "#ee7fac",
  "6": "#008a17",
  "7": "#6a4ce2",
};
export const UNCODED_COLOR = "#c9c1ba";

export function domainColor(code: string | null): string {
  return code === null ? UNCODED_COLOR : DOMAIN_COLORS[code.split(".")[0]];
}

/** Mix a colour with white; amount is the share of the colour kept. */
export function tint(hex: string, amount: number): string {
  const channels = [1, 3, 5].map((start) =>
    Number.parseInt(hex.slice(start, start + 2), 16),
  );
  const mixed = channels.map((value) =>
    Math.round(255 - (255 - value) * amount),
  );
  return `rgb(${mixed.join(",")})`;
}

export interface Model {
  data: PageData;
  risks: Risk[];
  names: Map<string, string>;
  descriptions: Map<string, string>;
}

export function buildModel(data: PageData): Model {
  const names = new Map<string, string>();
  const descriptions = new Map<string, string>();
  for (const domain of data.domain_taxonomy) {
    names.set(domain.code, domain.name);
    for (const subdomain of domain.subdomains) {
      names.set(subdomain.code, subdomain.name);
      descriptions.set(subdomain.code, subdomain.description);
    }
  }
  return { data, risks: buildRisks(data), names, descriptions };
}

/** A spread of examples, each from a different paper. */
export function pickExamples(risks: Risk[], count: number): Risk[] {
  const seen = new Set<number>();
  const picked: Risk[] = [];
  const step = Math.max(1, Math.floor(risks.length / (count * 3)));
  for (let index = 0; index < risks.length && picked.length < count; index++) {
    const risk = risks[(index * step) % risks.length];
    if (!seen.has(risk.document.id) && risk.entry.description) {
      seen.add(risk.document.id);
      picked.push(risk);
    }
  }
  return picked;
}

export function countPapers(risks: Risk[]): number {
  return new Set(risks.map((risk) => risk.document.id)).size;
}

/** Wrap the start of each word that begins with one of the terms. */
export function highlight(text: string, terms: string[]): ComponentChildren {
  if (terms.length === 0) {
    return text;
  }
  const parts: ComponentChildren[] = [];
  let last = 0;
  for (const match of text.matchAll(/[\p{L}\p{N}]+/gu)) {
    const word = toWords(match[0])[0] ?? "";
    const term = terms.find((candidate) => word.startsWith(candidate));
    if (term !== undefined) {
      const start = match.index;
      parts.push(text.slice(last, start));
      parts.push(<mark>{text.slice(start, start + term.length)}</mark>);
      last = start + term.length;
    }
  }
  parts.push(text.slice(last));
  return parts;
}

export function ExampleList({
  risks,
  terms = [],
}: {
  risks: Risk[];
  terms?: string[];
}) {
  return (
    <ul class="mk-examples">
      {risks.map((risk) => (
        <li key={risk.entry.id}>
          <span
            class="mk-dot"
            style={{ background: domainColor(risk.entry.subdomain_code) }}
          />
          <div>
            <strong>{highlight(risk.entry.name, terms)}</strong>
            {risk.entry.description && (
              <p class="mk-clamp">{highlight(risk.entry.description, terms)}</p>
            )}
            <p class="mk-source">
              {risk.document.ref} · {risk.document.title}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

export function Peek({
  title,
  definition,
  risks,
  onClose,
}: {
  title: string;
  definition: string | null;
  risks: Risk[];
  onClose: () => void;
}) {
  return (
    <div class="mk-peek">
      <div class="mk-peek-head">
        <h4>{title}</h4>
        <button type="button" class="mk-close" onClick={onClose}>
          Close
        </button>
      </div>
      {definition && <p>{definition}</p>}
      <p class="mk-strong">
        {risks.length.toLocaleString()} risks from {countPapers(risks)}{" "}
        frameworks. Some examples:
      </p>
      <ExampleList risks={pickExamples(risks, 4)} />
      <a class="mk-see-all" href="#see-all">
        See all {risks.length.toLocaleString()} risks →
      </a>
    </div>
  );
}
