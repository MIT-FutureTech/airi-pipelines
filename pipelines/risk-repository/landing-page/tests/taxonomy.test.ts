import { describe, expect, it } from "vitest";
import type { Domain } from "../src/data";
import { domainTerms, shortTermLabel, termLabel } from "../src/taxonomy";

function domain(subdomainCodes: string[]): Domain {
  return {
    code: "6",
    name: "Socioeconomic & Environmental",
    subdomains: subdomainCodes.map((code) => ({
      code,
      name: `Full name of ${code}`,
      description: "",
    })),
  };
}

describe("domainTerms", () => {
  it("gives subdomains their short names", () => {
    const terms = domainTerms([domain(["6.2"])]);
    const term = terms.get("6.2");
    if (term === undefined) {
      throw new Error("6.2 is missing");
    }
    expect(termLabel(term)).toBe("6.2 Full name of 6.2");
    expect(shortTermLabel(term)).toBe("6.2 Inequality & unemployment");
  });

  it("names the not-elsewhere-classified subdomain", () => {
    const term = domainTerms([domain(["6.X"])]).get("6.X");
    expect(term?.shortName).toBe("Not elsewhere classified");
  });

  it("rejects a subdomain without a short name", () => {
    expect(() => domainTerms([domain(["6.9"])])).toThrow(
      "Subdomain 6.9 has no short name",
    );
  });
});
