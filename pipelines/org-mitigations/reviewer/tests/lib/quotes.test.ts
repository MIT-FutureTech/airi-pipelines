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
      {
        shown: described,
        strength: "described",
        documentIds: ["Bank_001"],
        copies: [described, stated],
      },
    ]);
  });

  it("folds a quote into a longer one from the same document", () => {
    const short = quote(
      "Bank__2.2__1.1",
      "Bank obtained ISO 42001 certification.",
      "described",
    );
    const long = quote(
      "Bank__2.2__2.1",
      "In FY2025, Bank obtained ISO 42001 certification for AI.",
      "stated",
    );

    expect(distinctQuotes([short, long])).toEqual([
      {
        shown: long,
        strength: "described",
        documentIds: ["Bank_001"],
        copies: [long, short],
      },
    ]);
  });

  it("ignores case, spacing and punctuation", () => {
    const spaced = quote(
      "Bank__2.2__1.1",
      "Artificial Intelligence - Enterprise Policy",
      "stated",
    );
    const joined = quote(
      "Bank__2.2__2.1",
      "artificial intelligence-enterprise policy.",
      "stated",
    );

    expect(distinctQuotes([spaced, joined])).toEqual([
      {
        shown: spaced,
        strength: "stated",
        documentIds: ["Bank_001"],
        copies: [spaced, joined],
      },
    ]);
  });

  it("shows the same words from different documents once, with each document", () => {
    const first = quote("Bank__2.2__1.1", "We test our models.", "stated");
    const second = {
      ...quote("Bank__2.2__1.2", "We test our models.", "stated"),
      document_id: "Bank_002",
      excerpt_id: "Bank_002_excerpt1",
    };

    expect(distinctQuotes([first, second])).toEqual([
      {
        shown: first,
        strength: "stated",
        documentIds: ["Bank_001", "Bank_002"],
        copies: [first, second],
      },
    ]);
  });

  it("keeps a shorter quote from another document apart", () => {
    const long = quote("Bank__2.2__1.1", "We test our models often.", "stated");
    const short = {
      ...quote("Bank__2.2__1.2", "We test our models.", "stated"),
      document_id: "Bank_002",
      excerpt_id: "Bank_002_excerpt1",
    };

    expect(distinctQuotes([long, short]).map(({ shown }) => shown)).toEqual([
      long,
      short,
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
  const repeated: DistinctQuote = {
    shown: first,
    strength: "stated",
    documentIds: ["Bank_001"],
    copies: [first, copy],
  };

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
