import type { Risk } from "../search";
import { causalKey } from "../search";
import { DOMAIN_COLORS, type Model, tint } from "./shared";

export const RED = "#a32035";

export interface Tile {
  key: string;
  label: string;
  figure: string;
  background: string;
  outline: string;
  risks: Risk[];
  title: string;
  definition: string;
}

export interface TileRow {
  key: string;
  title: string;
  detail: string;
  swatch: string | null;
  tiles: Tile[];
}

export function domainRows(model: Model): TileRow[] {
  const { data, risks } = model;
  return data.domain_taxonomy.map((domain) => {
    const color = DOMAIN_COLORS[domain.code];
    const inDomain = risks.filter((r) => r.entry.domain_code === domain.code);
    return {
      key: domain.code,
      title: `${domain.code}. ${domain.name}`,
      detail: `${inDomain.length.toLocaleString()} risks`,
      swatch: color,
      tiles: domain.subdomains
        .filter((s) => !s.code.endsWith(".X"))
        .map((subdomain) => {
          const matching = inDomain.filter(
            (r) => r.entry.subdomain_code === subdomain.code,
          );
          return {
            key: subdomain.code,
            label: subdomain.name,
            figure: matching.length.toLocaleString(),
            background: tint(color, 0.18),
            outline: color,
            risks: matching,
            title: `${subdomain.code} ${subdomain.name}`,
            definition: subdomain.description,
          };
        }),
    };
  });
}

/** Causal values shaded by their share of the axis's risks. */
export function causalRows(model: Model): TileRow[] {
  const { data, risks } = model;
  return data.causal_taxonomy.map((axis) => {
    const key = causalKey(axis.name);
    const coded = risks.filter((r) => r.entry[key] !== null);
    return {
      key: axis.name,
      title: axis.name,
      detail:
        axis.name === "Entity"
          ? "Who or what caused it"
          : axis.name === "Intent"
            ? "Whether it was expected"
            : "When it occurs",
      swatch: null,
      tiles: axis.values.map((value) => {
        const matching = risks.filter((r) => r.entry[key] === value.name);
        const share = matching.length / coded.length;
        return {
          key: `${axis.name}:${value.name}`,
          label: value.name,
          figure: `${Math.round(100 * share)}%`,
          background: tint(RED, 0.06 + 0.4 * share),
          outline: RED,
          risks: matching,
          title: `${axis.name}: ${value.name}`,
          definition: value.description,
        };
      }),
    };
  });
}
