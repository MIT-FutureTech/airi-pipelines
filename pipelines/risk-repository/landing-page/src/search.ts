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
  /** A domain code such as "6", or a subdomain code such as "6.5". */
  domain: string | null;
}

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

function matchesDomain(entry: PageEntry, code: string | null): boolean {
  if (code === null) {
    return true;
  }
  return code.includes(".")
    ? entry.subdomain_code === code
    : entry.domain_code === code;
}
