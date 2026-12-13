import { useState } from "preact/hooks";
import { DOMAIN_COLORS, type Model, Peek, tint } from "./shared";

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface Placed<T> {
  item: T;
  box: Box;
}

const WIDTH = 1000;
const HEIGHT = 620;
const HEADER = 30;

/** Squarified treemap layout: items must be sorted largest first. */
function squarify<T>(
  items: { item: T; value: number }[],
  box: Box,
): Placed<T>[] {
  const total = items.reduce((sum, { value }) => sum + value, 0);
  const scale = (box.w * box.h) / total;
  let rest = items.map(({ item, value }) => ({ item, area: value * scale }));
  let free = { ...box };
  const placed: Placed<T>[] = [];

  function worst(row: { area: number }[], side: number): number {
    const sum = row.reduce((s, { area }) => s + area, 0);
    const max = Math.max(...row.map(({ area }) => area));
    const min = Math.min(...row.map(({ area }) => area));
    return Math.max(
      (side * side * max) / (sum * sum),
      (sum * sum) / (side * side * min),
    );
  }

  while (rest.length > 0) {
    const side = Math.min(free.w, free.h);
    let count = 1;
    while (
      count < rest.length &&
      worst(rest.slice(0, count + 1), side) <= worst(rest.slice(0, count), side)
    ) {
      count++;
    }
    const row = rest.slice(0, count);
    const rowArea = row.reduce((s, { area }) => s + area, 0);
    if (free.w >= free.h) {
      const width = rowArea / free.h;
      let y = free.y;
      for (const { item, area } of row) {
        const h = area / width;
        placed.push({ item, box: { x: free.x, y, w: width, h } });
        y += h;
      }
      free = { x: free.x + width, y: free.y, w: free.w - width, h: free.h };
    } else {
      const height = rowArea / free.w;
      let x = free.x;
      for (const { item, area } of row) {
        const w = area / height;
        placed.push({ item, box: { x, y: free.y, w, h: height } });
        x += w;
      }
      free = { x: free.x, y: free.y + height, w: free.w, h: free.h - height };
    }
    rest = rest.slice(count);
  }
  return placed;
}

function position(box: Box) {
  return {
    left: `${(100 * box.x) / WIDTH}%`,
    top: `${(100 * box.y) / HEIGHT}%`,
    width: `${(100 * box.w) / WIDTH}%`,
    height: `${(100 * box.h) / HEIGHT}%`,
  };
}

export function Treemap({ model }: { model: Model }) {
  const [openCode, setOpenCode] = useState<string | null>(null);
  const { data, risks, names, descriptions } = model;
  const count = (code: string) =>
    risks.filter((r) => r.entry.subdomain_code === code).length;
  const domains = data.domain_taxonomy
    .map((domain) => ({
      item: domain,
      value: risks.filter((r) => r.entry.domain_code === domain.code).length,
    }))
    .sort((a, b) => b.value - a.value);

  return (
    <div class="mk-card">
      <h3>Where the risks fall</h3>
      <p>
        Each box is a subdomain, sized by its number of risks. Click one to see
        examples.
      </p>
      <div class="mk-treemap" style={{ aspectRatio: `${WIDTH} / ${HEIGHT}` }}>
        {squarify(domains, { x: 0, y: 0, w: WIDTH, h: HEIGHT }).map(
          ({ item: domain, box }) => {
            const color = DOMAIN_COLORS[domain.code];
            const subdomains = domain.subdomains
              .map((s) => ({ item: s, value: count(s.code) }))
              .filter(({ value }) => value > 0)
              .sort((a, b) => b.value - a.value);
            const inner = {
              x: box.x + 2,
              y: box.y + HEADER,
              w: box.w - 4,
              h: box.h - HEADER - 2,
            };
            return [
              <div
                key={domain.code}
                class="mk-tm-domain"
                style={{ ...position(box), background: tint(color, 0.6) }}
              >
                <span class="mk-tm-domain-label">
                  {domain.code}. {domain.name}
                </span>
              </div>,
              ...squarify(subdomains, inner).map(({ item: s, box: b }) => (
                <button
                  type="button"
                  key={s.code}
                  class="mk-tm-cell"
                  title={`${s.code} ${s.name}: ${count(s.code)} risks`}
                  style={{
                    ...position(b),
                    background: tint(color, openCode === s.code ? 0.45 : 0.22),
                  }}
                  onClick={() =>
                    setOpenCode(openCode === s.code ? null : s.code)
                  }
                >
                  {b.w > 70 && b.h > 34 && (
                    <span>
                      {s.name} <strong>{count(s.code)}</strong>
                    </span>
                  )}
                </button>
              )),
            ];
          },
        )}
      </div>
      {openCode && (
        <Peek
          title={`${openCode} ${names.get(openCode)}`}
          definition={descriptions.get(openCode) ?? null}
          risks={risks.filter((r) => r.entry.subdomain_code === openCode)}
          onClose={() => setOpenCode(null)}
        />
      )}
    </div>
  );
}
