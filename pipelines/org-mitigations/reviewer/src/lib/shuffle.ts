import type { Company } from "@/lib/types";

// Changing the seed reshuffles every code's companies.
const SHUFFLE_SEED = "2026-12";

// Gives each code its own fixed order of companies. Adding or removing a
// company leaves the others in the same order.
export function shuffleCompanies(
  companies: Company[],
  codeRecordId: string,
): Company[] {
  return companies
    .map((company) => ({
      company,
      rank: hash(`${SHUFFLE_SEED} ${codeRecordId} ${company.company_id}`),
    }))
    .toSorted(
      (a, b) =>
        a.rank - b.rank ||
        a.company.company_id.localeCompare(b.company.company_id),
    )
    .map(({ company }) => company);
}

// FNV-1a, then MurmurHash3's finalizer so that similar inputs end up far apart
function hash(text: string): number {
  let value = 0x811c9dc5;
  for (let index = 0; index < text.length; index += 1) {
    value ^= text.charCodeAt(index);
    value = Math.imul(value, 0x01000193);
  }
  value ^= value >>> 16;
  value = Math.imul(value, 0x85ebca6b);
  value ^= value >>> 13;
  value = Math.imul(value, 0xc2b2ae35);
  value ^= value >>> 16;
  return value >>> 0;
}
