import { describe, expect, it } from "vitest";
import type { PageData, PageEntry } from "../src/data";
import {
  buildRisks,
  countByCause,
  countBySubdomain,
  countBySubdomainAndCause,
  filterRisks,
  isFullyClassified,
  NO_FILTERS,
  NOT_CODED,
  rankRisks,
  toWords,
} from "../src/search";

function entry(fields: Partial<PageEntry> & { id: string }): PageEntry {
  return {
    parent_id: null,
    document_id: 1,
    name: "A risk",
    description: null,
    is_risk: true,
    entity: null,
    intent: null,
    timing: null,
    domain_code: null,
    subdomain_code: null,
    ...fields,
  };
}

const DATA: PageData = {
  documents: [
    {
      id: 1,
      ref: "Doe2025",
      title: "A Survey of Harms",
      authors: "Doe & Roe",
      year: 2025,
      url: null,
    },
  ],
  entries: [
    entry({ id: "01.01.00", name: "Misuse", is_risk: false }),
    entry({
      id: "01.01.01",
      parent_id: "01.01.00",
      name: "Unintentional harm",
      description: "Accidents during deployment.",
      intent: "Unintentional",
      domain_code: "7",
      subdomain_code: "7.3",
    }),
    entry({
      id: "01.01.02",
      parent_id: "01.01.00",
      name: "Intentional harm",
      description: "Attacks by bad actors.",
      intent: "Intentional",
      domain_code: "4",
      subdomain_code: "4.2",
    }),
  ],
  causal_taxonomy: [],
  domain_taxonomy: [],
};

const RISKS = buildRisks(DATA);

function ids(filters: Partial<typeof NO_FILTERS>): string[] {
  return filterRisks(RISKS, { ...NO_FILTERS, ...filters }).map(
    (risk) => risk.entry.id,
  );
}

describe("buildRisks", () => {
  it("keeps only risks, with the groups above them", () => {
    expect(
      RISKS.map((risk) => [risk.entry.id, risk.groups.map((g) => g.name)]),
    ).toEqual([
      ["01.01.01", ["Misuse"]],
      ["01.01.02", ["Misuse"]],
    ]);
  });

  it("rejects a risk whose parent is missing", () => {
    const orphan = entry({ id: "01.02.01", parent_id: "01.02.00" });
    expect(() =>
      buildRisks({ ...DATA, entries: [...DATA.entries, orphan] }),
    ).toThrow("unknown parent");
  });
});

describe("toWords", () => {
  it("splits on punctuation and drops case and accents", () => {
    expect(toWords("Pre-deployment, Café AI")).toEqual([
      "pre",
      "deployment",
      "cafe",
      "ai",
    ]);
  });
});

describe("filterRisks", () => {
  it("keeps everything without filters", () => {
    expect(ids({})).toEqual(["01.01.01", "01.01.02"]);
  });

  it("matches words from their start", () => {
    expect(ids({ query: "intentional" })).toEqual(["01.01.02"]);
    expect(ids({ query: "attack" })).toEqual(["01.01.02"]);
  });

  it("needs every word of the query", () => {
    expect(ids({ query: "harm accidents" })).toEqual(["01.01.01"]);
  });

  it("searches the groups above a risk and its paper", () => {
    expect(ids({ query: "misuse" })).toEqual(["01.01.01", "01.01.02"]);
    expect(ids({ query: "doe2025" })).toEqual(["01.01.01", "01.01.02"]);
  });

  it("filters by causal value", () => {
    expect(ids({ intent: "Unintentional" })).toEqual(["01.01.01"]);
  });

  it("filters by domain or subdomain", () => {
    expect(ids({ domain: "4" })).toEqual(["01.01.02"]);
    expect(ids({ domain: "7.3" })).toEqual(["01.01.01"]);
    expect(ids({ domain: "7.1" })).toEqual([]);
  });
});

describe("counting", () => {
  const risks = buildRisks({
    ...DATA,
    entries: [
      ...DATA.entries,
      entry({ id: "01.02.00", name: "Uncoded", intent: "Intentional" }),
    ],
  });

  it("filters risks without a domain", () => {
    const uncoded = filterRisks(risks, { ...NO_FILTERS, domain: NOT_CODED });
    expect(uncoded.map((risk) => risk.entry.id)).toEqual(["01.02.00"]);
  });

  it("counts causal values under the other filters, ignoring their own", () => {
    const filters = { ...NO_FILTERS, intent: "Unintentional", domain: "4" };
    expect(countByCause(risks, filters, "intent")).toEqual(
      new Map([["Intentional", 1]]),
    );
  });

  it("counts risks not coded on a factor under null", () => {
    expect(countByCause(risks, NO_FILTERS, "entity")).toEqual(
      new Map([[null, 3]]),
    );
  });

  it("counts subdomains, ignoring the domain filter", () => {
    const filters = { ...NO_FILTERS, domain: "7.3", query: "misuse" };
    expect(countBySubdomain(risks, filters)).toEqual(
      new Map([
        ["7.3", 1],
        ["4.2", 1],
      ]),
    );
  });

  it("counts risks without a domain under X", () => {
    expect(countBySubdomain(risks, NO_FILTERS).get(NOT_CODED)).toBe(1);
  });
});

describe("isFullyClassified", () => {
  const classified = {
    entity: "AI",
    intent: "Other",
    timing: "Post-deployment",
    domain_code: "7",
    subdomain_code: "7.X",
  };

  function classifiedWith(fields: Partial<PageEntry>): boolean {
    const [risk] = buildRisks({
      ...DATA,
      entries: [entry({ id: "02.00.01", ...classified, ...fields })],
    });
    return isFullyClassified(risk);
  }

  it("accepts Other and not elsewhere classified as classifications", () => {
    expect(classifiedWith({})).toBe(true);
  });

  it("rejects risks without a domain", () => {
    expect(classifiedWith({ domain_code: null, subdomain_code: null })).toBe(
      false,
    );
  });

  it("rejects risks missing any causal value", () => {
    expect(classifiedWith({ timing: null })).toBe(false);
  });
});

describe("rankRisks", () => {
  it("puts risks whose names match the query first", () => {
    const ranked = rankRisks(RISKS, "intentional attacks");
    expect(ranked.map((risk) => risk.entry.id)).toEqual([
      "01.01.02",
      "01.01.01",
    ]);
  });

  it("keeps the order without a query", () => {
    expect(rankRisks(RISKS, "")).toBe(RISKS);
  });
});

describe("countBySubdomainAndCause", () => {
  it("counts each subdomain's risks by a causal value", () => {
    const filters = { ...NO_FILTERS, intent: "Intentional", domain: "7.3" };
    expect(countBySubdomainAndCause(RISKS, filters, "intent")).toEqual(
      new Map([
        ["7.3", new Map([["Unintentional", 1]])],
        ["4.2", new Map([["Intentional", 1]])],
      ]),
    );
  });

  it("keeps the filters on the other factors", () => {
    const filters = { ...NO_FILTERS, entity: "AI" };
    expect(countBySubdomainAndCause(RISKS, filters, "intent")).toEqual(
      new Map(),
    );
  });
});
