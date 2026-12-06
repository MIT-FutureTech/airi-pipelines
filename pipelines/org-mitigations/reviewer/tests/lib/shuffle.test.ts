import { describe, expect, it } from "vitest";
import { shuffleCompanies } from "@/lib/shuffle";
import type { Company } from "@/lib/types";

const COMPANIES: Company[] = Array.from({ length: 20 }, (_, index) => ({
  company_id: `recCompany${index}`,
  name: `Company ${index}`,
  sector: "Banking",
}));

function ids(companies: Company[]): string[] {
  return companies.map((company) => company.company_id);
}

describe("shuffleCompanies", () => {
  it("keeps every company", () => {
    expect(
      ids(shuffleCompanies(COMPANIES, "recModelCards")).toSorted(),
    ).toEqual(ids(COMPANIES).toSorted());
  });

  it("gives a code the same order every time", () => {
    expect(shuffleCompanies(COMPANIES, "recModelCards")).toEqual(
      shuffleCompanies(COMPANIES, "recModelCards"),
    );
  });

  it("gives different codes different orders", () => {
    expect(ids(shuffleCompanies(COMPANIES, "recModelCards"))).not.toEqual(
      ids(shuffleCompanies(COMPANIES, "recRedTeaming")),
    );
  });

  it("doesn't keep the original order", () => {
    expect(ids(shuffleCompanies(COMPANIES, "recModelCards"))).not.toEqual(
      ids(COMPANIES),
    );
  });

  it("leaves the other companies in order when one is added", () => {
    const [added, ...rest] = COMPANIES;
    const before = ids(shuffleCompanies(rest, "recModelCards"));
    const after = ids(shuffleCompanies(COMPANIES, "recModelCards")).filter(
      (id) => id !== added.company_id,
    );

    expect(after).toEqual(before);
  });
});
