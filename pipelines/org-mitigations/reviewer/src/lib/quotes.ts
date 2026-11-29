import { sortByStrength } from "@/lib/strength";
import type { Quote } from "@/lib/types";

// The same words from the same document can be quoted for several
// mitigations, sometimes from different excerpts or at different strengths.
export interface DistinctQuote {
  shown: Quote;
  copies: Quote[];
}

export function distinctQuotes(quotes: Quote[]): DistinctQuote[] {
  const copiesByText = Map.groupBy(sortByStrength(quotes), (quote) =>
    JSON.stringify([quote.document_id, quote.quote]),
  );
  return Array.from(copiesByText.values(), (copies) => ({
    shown: copies[0],
    copies,
  }));
}
