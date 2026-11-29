// biome-ignore-all lint/style/useNamingConvention: these fixtures mirror what Python outputs
import { describe, expect, it } from "vitest";
import { distinctQuotes } from "@/lib/quotes";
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
