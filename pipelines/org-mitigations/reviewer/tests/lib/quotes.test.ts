// biome-ignore-all lint/style/useNamingConvention: these fixtures mirror what Python outputs
import { describe, expect, it } from "vitest";
import {
  type DistinctQuote,
  distinctQuotes,
  isSupporting,
  toggleSupporting,
} from "@/lib/quotes";
import type { Quote, Strength } from "@/lib/types";

function quote(evidenceId: string, text: string, strength: Strength): Quote {
  return {
    record_id: `rec${evidenceId}`,
    evidence_id: evidenceId,
    mitigation_record_id: "recMitigation",
    document_id: "Bank_001",
    excerpt_id: "Bank_001_excerpt1",
    quote: text,
    strength,
    location: null,
  };
}

describe("distinctQuotes", () => {
  it("shows a quote repeated for another mitigation once, at its strongest", () => {
    const stated = quote("Bank__2.2__1.1", "Our board oversees AI.", "stated");
    const described = {
      ...quote("Bank__2.2__2.1", "Our board oversees AI.", "described"),
      excerpt_id: "Bank_001_excerpt2",
    };

    expect(distinctQuotes([stated, described])).toEqual([
      { shown: described, copies: [described, stated] },
    ]);
  });

  it("keeps the same words from different documents apart", () => {
    const first = quote("Bank__2.2__1.1", "We test our models.", "stated");
    const second = {
      ...quote("Bank__2.2__1.2", "We test our models.", "stated"),
      document_id: "Bank_002",
      excerpt_id: "Bank_002_excerpt1",
    };

    expect(distinctQuotes([first, second])).toEqual([
      { shown: first, copies: [first] },
      { shown: second, copies: [second] },
    ]);
  });

  it("puts stronger quotes first", () => {
    const reference = quote("Bank__2.2__1.1", "See our policy.", "reference");
    const described = quote("Bank__2.2__1.2", "We red-team.", "described");

    expect(
      distinctQuotes([reference, described]).map(({ shown }) => shown),
    ).toEqual([described, reference]);
  });
});

describe("ticking a quote", () => {
  const first = quote("Bank__2.2__1.1", "Our board oversees AI.", "stated");
  const copy = quote("Bank__2.2__2.1", "Our board oversees AI.", "stated");
  const repeated: DistinctQuote = { shown: first, copies: [first, copy] };

  it("ticks every copy", () => {
    expect(toggleSupporting(repeated, ["recOther"])).toEqual([
      "recOther",
      "recBank__2.2__1.1",
      "recBank__2.2__2.1",
    ]);
  });

  it("unticks every copy and leaves other quotes ticked", () => {
    const supporting = ["recBank__2.2__2.1", "recOther", "recBank__2.2__1.1"];

    expect(toggleSupporting(repeated, supporting)).toEqual(["recOther"]);
  });

  it("counts a quote as ticked if any copy is", () => {
    expect(isSupporting(repeated, ["recBank__2.2__2.1"])).toBe(true);
    expect(isSupporting(repeated, ["recOther"])).toBe(false);
  });

  it("unticks a quote with only some copies ticked", () => {
    expect(toggleSupporting(repeated, ["recBank__2.2__2.1"])).toEqual([]);
  });
});
