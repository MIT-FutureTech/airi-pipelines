import { escapeFormulaString, listAllRecords } from "@api/_airtable";
import { readAirtableEnv, type WorkerEnv } from "@api/_env";
import { errorResponse, handleError } from "@api/_http";
import {
  countReviews,
  type JudgementFields,
  REVIEW_COUNT_FIELDS,
} from "@api/_judgements";
import { userEmail } from "@api/_user";
import type { ReviewCountsResponse } from "@shared/judgements";

export default async function handler(
  request: Request,
  env: WorkerEnv,
): Promise<Response> {
  if (request.method !== "GET") {
    return errorResponse(405, "Method not allowed");
  }
  const email = userEmail(request, env);
  if (email === null) {
    return errorResponse(401, "No user is signed in");
  }
  try {
    const airtable = readAirtableEnv(env);
    const records = await listAllRecords<JudgementFields>(
      airtable.pat,
      airtable.baseId,
      airtable.judgementsTable,
      {
        filterByFormula: `AND({Reviewer}!="${escapeFormulaString(email)}", {Decision}!="")`,
        fields: REVIEW_COUNT_FIELDS,
      },
    );
    const body: ReviewCountsResponse = { counts: countReviews(records) };
    return Response.json(body);
  } catch (error) {
    return handleError(error);
  }
}
