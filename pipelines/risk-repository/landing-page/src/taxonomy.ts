import type { Domain } from "./data";
import { NOT_CODED } from "./search";

/** Airtable has no descriptions for the domains, so these come from the site. */
const DOMAIN_DESCRIPTIONS = new Map([
  [
    "1",
    "Risks related to unfair treatment, harmful content exposure, and unequal AI performance across different groups and individuals.",
  ],
  [
    "2",
    "Risks related to unauthorized access to sensitive information and vulnerabilities in AI systems that can be exploited by malicious actors.",
  ],
  [
    "3",
    "Risks related to AI systems generating or spreading false information that can mislead users and undermine shared understanding of reality.",
  ],
  [
    "4",
    "Risks related to intentional misuse of AI systems by bad actors for harmful purposes including disinformation, cyberattacks, and fraud.",
  ],
  [
    "5",
    "Risks related to problematic relationships between humans and AI systems, including overreliance and loss of human agency.",
  ],
  [
    "6",
    "Risks related to AI's impact on society, economy, governance, and the environment, including inequality and resource concentration.",
  ],
  [
    "7",
    "Risks related to AI systems that fail to operate safely, pursue misaligned goals, lack robustness, or possess dangerous capabilities.",
  ],
]);

/** A domain, a subdomain, or the stand-in for risks without a domain. */
export interface DomainTerm {
  code: string;
  name: string;
  description: string;
}

export function domainTerms(taxonomy: Domain[]): Map<string, DomainTerm> {
  const terms = new Map<string, DomainTerm>();
  for (const domain of taxonomy) {
    const description = DOMAIN_DESCRIPTIONS.get(domain.code);
    if (description === undefined) {
      throw new Error(`Domain ${domain.code} has no description`);
    }
    terms.set(domain.code, {
      code: domain.code,
      name: domain.name,
      description,
    });
    for (const subdomain of domain.subdomains) {
      terms.set(subdomain.code, subdomain);
    }
  }
  terms.set(NOT_CODED, {
    code: NOT_CODED,
    name: "Not coded by domain",
    description: "Risks that were not classified with the Domain Taxonomy.",
  });
  return terms;
}

/** How a term reads on its own, such as "6.5 Governance failure". */
export function termLabel(term: DomainTerm): string {
  if (term.code === NOT_CODED) {
    return term.name;
  }
  return term.code.includes(".")
    ? `${term.code} ${term.name}`
    : `${term.code}. ${term.name}`;
}
