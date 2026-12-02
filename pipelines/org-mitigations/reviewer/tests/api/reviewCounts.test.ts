import type { WorkerEnv } from "@api/_env";
import handler from "@api/reviewCounts";
import { afterEach, describe, expect, it, vi } from "vitest";

const ENV: WorkerEnv = {
  AIRTABLE_PAT: "pat-test",
  AIRTABLE_BASE_ID: "appTest",
  AIRTABLE_JUDGEMENTS_TABLE: "Mitigation Judgements",
};

const URL_PATH = "https://reviewer.example.com/api/review-counts";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("GET /api/review-counts", () => {
  it("counts other people's decided reviews of each cell", async () => {
    const urls: URL[] = [];
    vi.stubGlobal("fetch", (input: string) => {
      urls.push(new URL(input));
      return Promise.resolve(
        Response.json({
          records: [
            {
              id: "recFirst",
              createdTime: "2026-11-22T00:00:00.000Z",
              fields: { Company: ["recBank"], Code: ["recDomain22"] },
            },
            {
              id: "recSecond",
              createdTime: "2026-11-22T00:00:00.000Z",
              fields: { Company: ["recBank"], Code: ["recDomain22"] },
            },
          ],
        }),
      );
    });

    const response = await handler(
      new Request(URL_PATH, {
        headers: {
          "Cf-Access-Authenticated-User-Email": "someone@example.com",
        },
      }),
      ENV,
    );

    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({
      counts: [
        {
          companyId: "recBank",
          codeRecordId: "recDomain22",
          otherReviewers: 2,
        },
      ],
    });
    expect(urls[0].searchParams.get("filterByFormula")).toBe(
      'AND({Reviewer}!="someone@example.com", {Decision}!="")',
    );
    expect(urls[0].searchParams.getAll("fields[]")).toEqual([
      "Company",
      "Code",
    ]);
  });

  it("refuses a request without a signed-in user", async () => {
    const response = await handler(new Request(URL_PATH), ENV);

    expect(response.status).toBe(401);
  });

  it("refuses other methods", async () => {
    const response = await handler(
      new Request(URL_PATH, { method: "PUT" }),
      ENV,
    );

    expect(response.status).toBe(405);
  });
});
