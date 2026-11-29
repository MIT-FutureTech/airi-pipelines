import { STRENGTHS, sortByStrength, strongest } from "@/lib/strength";
import type { Quote, Strength } from "@/lib/types";

// Several of a company's mitigations can quote the same passage, each
// trimming it differently or rating it at a different strength, and a
// company can repeat the same words in several documents.
export interface DistinctQuote {
  shown: Quote;
  strength: Strength;
  documentIds: string[];
  copies: Quote[];
}

interface ComparableQuote {
  quote: Quote;
  words: string;
}

export function distinctQuotes(quotes: Quote[]): DistinctQuote[] {
  const longestFirst = sortByStrength(quotes)
    .map((quote) => ({ quote, words: comparableWords(quote.quote) }))
    .toSorted((a, b) => b.words.length - a.words.length);
  const groups: ComparableQuote[][] = [];
  for (const candidate of longestFirst) {
    const group = groups.find((copies) =>
      copies.some((copy) => repeats(candidate, copy)),
    );
    if (group === undefined) {
      groups.push([candidate]);
    } else {
      group.push(candidate);
    }
  }
  return groups
    .map((group) => {
      const copies = group.map(({ quote }) => quote);
      return {
        shown: copies[0],
        strength: strongest(copies),
        documentIds: [...new Set(copies.map((copy) => copy.document_id))],
        copies,
      };
    })
    .toSorted(
      (a, b) => STRENGTHS.indexOf(a.strength) - STRENGTHS.indexOf(b.strength),
    );
}

function repeats(candidate: ComparableQuote, longer: ComparableQuote): boolean {
  if (candidate.quote.document_id === longer.quote.document_id) {
    return longer.words.includes(candidate.words);
  }
  return longer.words === candidate.words;
}

function comparableWords(text: string): string {
  return text.toLowerCase().replace(/\W+/g, " ").trim();
}

export function isSupporting(
  quote: DistinctQuote,
  supportingRecordIds: string[],
): boolean {
  return quote.copies.some((copy) =>
    supportingRecordIds.includes(copy.record_id),
  );
}

export function toggleSupporting(
  quote: DistinctQuote,
  supportingRecordIds: string[],
): string[] {
  const recordIds = quote.copies.map((copy) => copy.record_id);
  if (isSupporting(quote, supportingRecordIds)) {
    return supportingRecordIds.filter(
      (recordId) => !recordIds.includes(recordId),
    );
  }
  return [...supportingRecordIds, ...recordIds];
}
