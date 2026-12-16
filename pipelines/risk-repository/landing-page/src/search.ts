import type { PageData, PageDocument, PageEntry } from "./data";

/** A risk with what's needed to show and search it. */
export interface Risk {
  entry: PageEntry;
  document: PageDocument;
  /** The groups above the risk, outermost first. */
  groups: PageEntry[];
  words: string[];
}

export interface Filters {
  query: string;
  entity: string | null;
  intent: string | null;
  timing: string | null;
  /**
   * A domain code such as "6", a subdomain code such as "6.5", or
   * {@link NOT_CODED} for risks without a domain.
   */
  domain: string | null;
}

/** The taxonomy's code for risks that were not coded with a domain. */
export const NOT_CODED = "X";

export type CausalKey = "entity" | "intent" | "timing";

const CAUSAL_KEYS = new Map<string, CausalKey>([
  ["Entity", "entity"],
  ["Intent", "intent"],
  ["Timing", "timing"],
]);

/** The filter that holds values of the causal axis with this name. */
export function causalKey(axisName: string): CausalKey {
  const key = CAUSAL_KEYS.get(axisName);
  if (key === undefined) {
    throw new Error(`Unknown causal axis: ${axisName}`);
  }
  return key;
}

export function causalChange(
  key: CausalKey,
  value: string | null,
): Partial<Filters> {
  const change: Partial<Filters> = {};
  change[key] = value;
  return change;
}

export const NO_FILTERS: Filters = {
  query: "",
  entity: null,
  intent: null,
  timing: null,
  domain: null,
};

export function buildRisks(data: PageData): Risk[] {
  const documents = new Map(data.documents.map((doc) => [doc.id, doc]));
  const entries = new Map(data.entries.map((entry) => [entry.id, entry]));
  return data.entries
    .filter((entry) => entry.is_risk)
    .map((entry) => {
      const document = documents.get(entry.document_id);
      if (document === undefined) {
        throw new Error(`${entry.id} belongs to an unknown document`);
      }
      const groups = ancestors(entry, entries);
      const text = [
        entry.name,
        entry.description ?? "",
        ...groups.map((group) => group.name),
        document.title,
        document.ref,
      ].join(" ");
      return { entry, document, groups, words: toWords(text) };
    });
}

function ancestors(
  entry: PageEntry,
  entries: Map<string, PageEntry>,
): PageEntry[] {
  const groups: PageEntry[] = [];
  let parentId = entry.parent_id;
  while (parentId !== null) {
    const parent = entries.get(parentId);
    if (parent === undefined) {
      throw new Error(`${entry.id} has an unknown parent ${parentId}`);
    }
    groups.unshift(parent);
    parentId = parent.parent_id;
  }
  return groups;
}

/** Split text into lowercase words, without accents. */
export function toWords(text: string): string[] {
  return text
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .split(/[^\p{L}\p{N}]+/u)
    .filter((word) => word !== "");
}

/**
 * Keep the risks that match every filter. Each word of the query must begin a
 * word of the risk, so "intentional" does not find "unintentional".
 */
export function filterRisks(risks: Risk[], filters: Filters): Risk[] {
  const terms = toWords(filters.query);
  return risks.filter(
    ({ entry, words }) =>
      (filters.entity === null || entry.entity === filters.entity) &&
      (filters.intent === null || entry.intent === filters.intent) &&
      (filters.timing === null || entry.timing === filters.timing) &&
      matchesDomain(entry, filters.domain) &&
      terms.every((term) => words.some((word) => word.startsWith(term))),
  );
}

/**
 * Whether a risk has a domain and a value for every causal factor. "Other"
 * and "not elsewhere classified" count as values.
 */
export function isFullyClassified({ entry }: Risk): boolean {
  return (
    entry.domain_code !== null &&
    entry.entity !== null &&
    entry.intent !== null &&
    entry.timing !== null
  );
}

/**
 * Put the risks whose names match more of the query first, keeping the order
 * of risks that match equally well.
 */
export function rankRisks(risks: Risk[], query: string): Risk[] {
  const terms = toWords(query);
  if (terms.length === 0) {
    return risks;
  }
  return risks
    .map((risk) => {
      const words = toWords(risk.entry.name);
      const score = terms.filter((term) =>
        words.some((word) => word.startsWith(term)),
      ).length;
      return { risk, score };
    })
    .sort((a, b) => b.score - a.score)
    .map(({ risk }) => risk);
}

function matchesDomain(entry: PageEntry, code: string | null): boolean {
  if (code === null) {
    return true;
  }
  if (code === NOT_CODED) {
    return entry.domain_code === null;
  }
  return code.includes(".")
    ? entry.subdomain_code === code
    : entry.domain_code === code;
}

/**
 * How many risks each value of a causal filter would match, keeping the other
 * filters. Risks not coded on that factor count under null.
 */
export function countByCause(
  risks: Risk[],
  filters: Filters,
  key: CausalKey,
): Map<string | null, number> {
  const others = { ...filters, ...causalChange(key, null) };
  return tally(filterRisks(risks, others), (risk) => risk.entry[key]);
}

/**
 * How many risks each subdomain would match, keeping the other filters. Risks
 * without a domain count under {@link NOT_CODED}.
 */
export function countBySubdomain(
  risks: Risk[],
  filters: Filters,
): Map<string, number> {
  return tally(
    filterRisks(risks, { ...filters, domain: null }),
    (risk) => risk.entry.subdomain_code ?? NOT_CODED,
  );
}

/**
 * For each subdomain, how many risks have each value of a causal factor,
 * keeping the filters on search and the other factors.
 */
export function countBySubdomainAndCause(
  risks: Risk[],
  filters: Filters,
  key: CausalKey,
): Map<string, Map<string | null, number>> {
  const others = { ...filters, ...causalChange(key, null), domain: null };
  const counts = new Map<string, Map<string | null, number>>();
  for (const risk of filterRisks(risks, others)) {
    const subdomain = risk.entry.subdomain_code ?? NOT_CODED;
    let row = counts.get(subdomain);
    if (row === undefined) {
      row = new Map();
      counts.set(subdomain, row);
    }
    const value = risk.entry[key];
    row.set(value, (row.get(value) ?? 0) + 1);
  }
  return counts;
}

function tally<K>(risks: Risk[], keyOf: (risk: Risk) => K): Map<K, number> {
  const counts = new Map<K, number>();
  for (const risk of risks) {
    const key = keyOf(risk);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return counts;
}
