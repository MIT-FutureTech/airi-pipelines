import { describe, expect, it } from "vitest";
import { formatRoute, parseRoute, type Route } from "@/lib/route";

const ORIGIN = "https://reviewer.test";

function parse(path: string): Route {
  return parseRoute(new URL(path, ORIGIN).href);
}

const ROUTES: Route[] = [
  { name: "table" },
  { name: "classes", taxonomy: "Domain" },
  { name: "classes", taxonomy: "Instrument" },
  { name: "classes", taxonomy: "Practice" },
  { name: "class", taxonomy: "Domain", codeSlug: "2.1", companyId: null },
  {
    name: "class",
    taxonomy: "Practice",
    codeSlug: "model-cards",
    companyId: "recBank",
  },
];

describe("parseRoute", () => {
  it("reads each taxonomy's classes", () => {
    expect(parse("/domains")).toEqual({ name: "classes", taxonomy: "Domain" });
    expect(parse("/instruments")).toEqual({
      name: "classes",
      taxonomy: "Instrument",
    });
    expect(parse("/practices")).toEqual({
      name: "classes",
      taxonomy: "Practice",
    });
  });

  it("reads a class, with or without one of its companies", () => {
    expect(parse("/domains/2.1")).toEqual({
      name: "class",
      taxonomy: "Domain",
      codeSlug: "2.1",
      companyId: null,
    });
    expect(parse("/practices/model-cards/recBank")).toEqual({
      name: "class",
      taxonomy: "Practice",
      codeSlug: "model-cards",
      companyId: "recBank",
    });
  });

  it("reads the table", () => {
    expect(parse("/table")).toEqual({ name: "table" });
  });

  it("falls back to the practices for a path it doesn't know", () => {
    const practices: Route = { name: "classes", taxonomy: "Practice" };

    expect(parse("/")).toEqual(practices);
    expect(parse("/nowhere")).toEqual(practices);
    expect(parse("/table/more")).toEqual(practices);
    expect(parse("/practices/model-cards/recBank/more")).toEqual(practices);
  });

  it("ignores a trailing slash", () => {
    expect(parse("/practices/")).toEqual({
      name: "classes",
      taxonomy: "Practice",
    });
  });
});

describe("formatRoute", () => {
  it("formats a path that reads back as the same route", () => {
    for (const route of ROUTES) {
      expect(parse(formatRoute(route))).toEqual(route);
    }
  });
});
