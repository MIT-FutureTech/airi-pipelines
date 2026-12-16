import type { CausalAxis, Domain } from "./data";
import { type CausalKey, causalKey, NOT_CODED } from "./search";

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

/** Short subdomain names for labels where space is tight. */
const SUBDOMAIN_SHORT_NAMES = new Map([
  ["1.1", "Discrimination"],
  ["1.2", "Toxic content"],
  ["1.3", "Unequal performance"],
  ["2.1", "Loss of privacy"],
  ["2.2", "AI security vulnerabilities"],
  ["3.1", "False information"],
  ["3.2", "Loss of consensus reality"],
  ["4.1", "Disinformation & influence"],
  ["4.2", "AI weapons & cyberattacks"],
  ["4.3", "AI fraud & scams"],
  ["5.1", "Overreliance & unsafe use"],
  ["5.2", "Loss of human agency"],
  ["6.1", "Power centralization"],
  ["6.2", "Inequality & unemployment"],
  ["6.3", "Devaluation of human creativity"],
  ["6.4", "Competitive dynamics"],
  ["6.5", "Governance failure"],
  ["6.6", "Environmental harm"],
  ["7.1", "AI misalignment"],
  ["7.2", "Dangerous capabilities"],
  ["7.3", "Capability & robustness"],
  ["7.4", "Transparency & interpretability"],
  ["7.5", "AI welfare"],
  ["7.6", "Multi-agent risks"],
]);

const AXIS_QUESTIONS = new Map([
  ["Entity", "Who or what causes the risk?"],
  ["Intent", "Is the risk an expected outcome of pursuing a goal?"],
  ["Timing", "When does the risk occur?"],
]);

/** The question that a causal axis answers, such as "When does the risk occur?" */
export function axisQuestion(axis: CausalAxis): string {
  const question = AXIS_QUESTIONS.get(axis.name);
  if (question === undefined) {
    throw new Error(`Unknown causal axis: ${axis.name}`);
  }
  return question;
}

/** The description of a causal value, such as "Occurring before the AI is deployed". */
export function causalDescription(
  taxonomy: CausalAxis[],
  key: CausalKey,
  value: string,
): string {
  const axis = taxonomy.find((candidate) => causalKey(candidate.name) === key);
  const description = axis?.values.find(
    (candidate) => candidate.name === value,
  )?.description;
  if (axis === undefined || description === undefined) {
    throw new Error(`Unknown ${key}: ${value}`);
  }
  return description;
}

/** A domain, a subdomain, or the stand-in for risks without a domain. */
export interface DomainTerm {
  code: string;
  name: string;
  shortName: string;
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
      shortName: domain.name,
      description,
    });
    for (const subdomain of domain.subdomains) {
      terms.set(subdomain.code, {
        ...subdomain,
        shortName: subdomainShortName(subdomain.code),
      });
    }
  }
  terms.set(NOT_CODED, {
    code: NOT_CODED,
    name: "Not coded by domain",
    shortName: "Not coded by domain",
    description: "Risks that were not classified with the Domain Taxonomy.",
  });
  return terms;
}

function subdomainShortName(code: string): string {
  if (code.endsWith(".X")) {
    return "Not elsewhere classified";
  }
  const shortName = SUBDOMAIN_SHORT_NAMES.get(code);
  if (shortName === undefined) {
    throw new Error(`Subdomain ${code} has no short name`);
  }
  return shortName;
}

/** How a term reads on its own, such as "6.5 Governance failure". */
export function termLabel(term: DomainTerm): string {
  return label(term, term.name);
}

/** A term's label with its short name, such as "6.2 Inequality & unemployment". */
export function shortTermLabel(term: DomainTerm): string {
  return label(term, term.shortName);
}

function label(term: DomainTerm, name: string): string {
  if (term.code === NOT_CODED) {
    return name;
  }
  return term.code.includes(".")
    ? `${term.code} ${name}`
    : `${term.code}. ${name}`;
}
