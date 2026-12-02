import type { Judgement } from "@shared/judgements";
import { describe, expect, it } from "vitest";
import { cellKey } from "@/lib/cells";
import { emptyJudgement } from "@/lib/judgements";
import { classProgress, isComplete, isReviewed } from "@/lib/progress";
import type { Company } from "@/lib/types";

function companies(count: number): Company[] {
  return Array.from({ length: count }, (_, index) => ({
    company_id: `recCompany${index}`,
    name: `Company ${index}`,
    sector: "Banking",
  }));
}

function decided(company: Company): [string, Judgement] {
  return [
    cellKey(company.company_id, "recModelCards"),
    {
      ...emptyJudgement(company.company_id, "recModelCards"),
      decision: "no",
    },
  ];
}

describe("isReviewed", () => {
  const cell = cellKey("recBank", "recModelCards");

  it("counts the user's decision", () => {
    const judgements = new Map([
      [
        cell,
        {
          ...emptyJudgement("recBank", "recModelCards"),
          decision: "yes" as const,
        },
      ],
    ]);

    expect(isReviewed(cell, judgements, new Map())).toBe(true);
  });

  it("counts someone else's decision", () => {
    expect(isReviewed(cell, new Map(), new Map([[cell, 1]]))).toBe(true);
  });

  it("doesn't count a judgement without a decision", () => {
    const judgements = new Map([
      [cell, { ...emptyJudgement("recBank", "recModelCards"), comment: "Hmm" }],
    ]);

    expect(isReviewed(cell, judgements, new Map())).toBe(false);
  });
});

describe("classProgress", () => {
  it("counts the companies anyone has reviewed", () => {
    const [first, second, third] = companies(3);
    const judgements = new Map([decided(first)]);
    const otherReviewers = new Map([
      [cellKey(first.company_id, "recModelCards"), 2],
      [cellKey(third.company_id, "recModelCards"), 1],
      [cellKey(second.company_id, "recRedTeaming"), 1],
    ]);

    expect(
      classProgress(
        [first, second, third],
        "recModelCards",
        judgements,
        otherReviewers,
      ),
    ).toEqual({ reviewed: 2, target: 3 });
  });

  it("aims for twelve companies when a class has more", () => {
    expect(
      classProgress(companies(40), "recModelCards", new Map(), new Map()),
    ).toEqual({ reviewed: 0, target: 12 });
  });
});

describe("isComplete", () => {
  it("is complete once the target is reached", () => {
    expect(isComplete({ reviewed: 11, target: 12 })).toBe(false);
    expect(isComplete({ reviewed: 12, target: 12 })).toBe(true);
    expect(isComplete({ reviewed: 13, target: 12 })).toBe(true);
  });

  it("isn't complete with nothing to review", () => {
    expect(isComplete({ reviewed: 0, target: 0 })).toBe(false);
  });
});
