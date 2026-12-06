import type { Judgement } from "@shared/judgements";
import { cellKey } from "@/lib/cells";
import type { Company } from "@/lib/types";

export const TARGET_COMPANIES = 12;

export interface ClassProgress {
  reviewed: number;
  target: number;
}

export function isReviewed(
  cell: string,
  judgements: Map<string, Judgement>,
  otherReviewers: Map<string, number>,
): boolean {
  const decision = judgements.get(cell)?.decision ?? null;
  return decision !== null || (otherReviewers.get(cell) ?? 0) > 0;
}

// A class needs a set number of its companies reviewed, or all of them if it
// has fewer.
export function classProgress(
  companies: Company[],
  codeRecordId: string,
  judgements: Map<string, Judgement>,
  otherReviewers: Map<string, number>,
): ClassProgress {
  const reviewed = companies.filter((company) =>
    isReviewed(
      cellKey(company.company_id, codeRecordId),
      judgements,
      otherReviewers,
    ),
  );
  return {
    reviewed: reviewed.length,
    target: Math.min(TARGET_COMPANIES, companies.length),
  };
}

export function isComplete(progress: ClassProgress): boolean {
  return progress.target > 0 && progress.reviewed >= progress.target;
}
