import {
  DECISIONS,
  type Decision,
  type Judgement,
  type ReviewCount,
  type SaveJudgementRequest,
} from "@shared/judgements";
import { cellKey } from "@/lib/cells";

export const DECISION_LABELS: Record<Decision, string> = {
  yes: "Yes",
  no: "No",
  unsure: "Unsure",
};

export function parseDecision(value: string): Decision {
  const decision = DECISIONS.find((candidate) => candidate === value);
  if (decision === undefined) {
    throw new Error(`Unknown decision ${value}`);
  }
  return decision;
}

export function emptyJudgement(
  companyId: string,
  codeRecordId: string,
): Judgement {
  return {
    companyId,
    codeRecordId,
    decision: null,
    comment: "",
    supportingQuoteRecordIds: [],
  };
}

export function judgementsByCell(
  judgements: Judgement[],
): Map<string, Judgement> {
  return new Map(
    judgements.map((judgement) => [
      cellKey(judgement.companyId, judgement.codeRecordId),
      judgement,
    ]),
  );
}

export function otherReviewersByCell(
  counts: ReviewCount[],
): Map<string, number> {
  return new Map(
    counts.map((count) => [
      cellKey(count.companyId, count.codeRecordId),
      count.otherReviewers,
    ]),
  );
}

export function saveRequest(
  judgement: Judgement,
  companyName: string,
  codeKey: string,
): SaveJudgementRequest {
  return { ...judgement, companyName, codeKey };
}
