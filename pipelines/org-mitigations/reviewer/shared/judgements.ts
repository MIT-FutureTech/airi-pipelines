export type Decision = "yes" | "no" | "unsure";

export const DECISIONS: readonly Decision[] = ["yes", "no", "unsure"];

export interface Judgement {
  companyId: string;
  codeRecordId: string;
  decision: Decision | null;
  comment: string;
  supportingQuoteRecordIds: string[];
}

export interface JudgementsResponse {
  judgements: Judgement[];
}

export interface SaveJudgementRequest {
  companyId: string;
  companyName: string;
  codeRecordId: string;
  codeKey: string;
  decision: Decision | null;
  comment: string;
  supportingQuoteRecordIds: string[];
}

// Says how many other people have decided a cell, but not what they decided,
// so that each review stays blind.
export interface ReviewCount {
  companyId: string;
  codeRecordId: string;
  otherReviewers: number;
}

export interface ReviewCountsResponse {
  counts: ReviewCount[];
}
