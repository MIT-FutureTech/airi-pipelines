import type { ComponentChildren } from "preact";
import { toWords } from "./search";

/** Mark the start of each word that begins with one of the search terms. */
export function highlight(text: string, terms: string[]): ComponentChildren {
  if (terms.length === 0) {
    return text;
  }
  const parts: ComponentChildren[] = [];
  let last = 0;
  for (const match of text.matchAll(/[\p{L}\p{N}]+/gu)) {
    const [word = ""] = toWords(match[0]);
    const term = terms.find((candidate) => word.startsWith(candidate));
    if (term !== undefined) {
      const end = match.index + Math.min(term.length, match[0].length);
      parts.push(
        text.slice(last, match.index),
        <mark>{text.slice(match.index, end)}</mark>,
      );
      last = end;
    }
  }
  parts.push(text.slice(last));
  return parts;
}
