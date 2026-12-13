import { useState } from "preact/hooks";
import type { PageDocument, PageEntry } from "../data";
import {
  DOMAIN_COLORS,
  domainColor,
  type Model,
  UNCODED_COLOR,
} from "./shared";

const FIRST_NEW_PAPER = 75;

function year(document: PageDocument): number {
  return Number(document.ref.match(/(\d{4})[a-z]?$/)?.[1] ?? 0);
}

export function FrameworkShelf({ model }: { model: Model }) {
  const [openId, setOpenId] = useState<number | null>(null);
  const [showAll, setShowAll] = useState(false);
  const { data, risks } = model;
  const papers = [...data.documents].sort(
    (a, b) => year(b) - year(a) || a.ref.localeCompare(b.ref),
  );
  const shown = showAll ? papers : papers.slice(0, 12);
  const open = papers.find((paper) => paper.id === openId);

  return (
    <div class="mk-card">
      <h3>127 frameworks</h3>
      <div class="mk-legend">
        {data.domain_taxonomy.map((domain) => (
          <span key={domain.code}>
            <span
              class="mk-dot"
              style={{ background: DOMAIN_COLORS[domain.code] }}
            />
            {domain.code}. {domain.name}
          </span>
        ))}
        <span>
          <span class="mk-dot" style={{ background: UNCODED_COLOR }} />
          Not coded
        </span>
      </div>
      <div class="mk-shelf">
        {shown.map((paper) => {
          const own = risks.filter((r) => r.document.id === paper.id);
          const counts = [
            ...data.domain_taxonomy.map((d) => ({
              color: DOMAIN_COLORS[d.code],
              n: own.filter((r) => r.entry.domain_code === d.code).length,
            })),
            {
              color: UNCODED_COLOR,
              n: own.filter((r) => r.entry.domain_code === null).length,
            },
          ];
          return (
            <button
              type="button"
              key={paper.id}
              class={`mk-paper${paper.id === openId ? " mk-active" : ""}`}
              onClick={() => setOpenId(paper.id === openId ? null : paper.id)}
            >
              <span class="mk-paper-top">
                <strong>{paper.ref}</strong>
                {paper.id >= FIRST_NEW_PAPER && (
                  <span class="mk-badge">New in v5</span>
                )}
              </span>
              <span class="mk-paper-title">{paper.title}</span>
              <span class="mk-bar">
                {counts
                  .filter(({ n }) => n > 0)
                  .map(({ color, n }) => (
                    <span
                      key={color}
                      style={{ background: color, flexGrow: n }}
                    />
                  ))}
              </span>
              <span>{own.length} risks</span>
            </button>
          );
        })}
      </div>
      {!showAll && (
        <button
          type="button"
          class="mk-see-all mk-button-link"
          onClick={() => setShowAll(true)}
        >
          Show all {papers.length} frameworks
        </button>
      )}
      {open && (
        <div class="mk-peek">
          <div class="mk-peek-head">
            <h4>{open.title}</h4>
            <button
              type="button"
              class="mk-close"
              onClick={() => setOpenId(null)}
            >
              Close
            </button>
          </div>
          <p>The paper's own taxonomy, as its authors present it:</p>
          <Tree
            entries={data.entries.filter((e) => e.document_id === open.id)}
            parentId={null}
          />
        </div>
      )}
    </div>
  );
}

function Tree({
  entries,
  parentId,
}: {
  entries: PageEntry[];
  parentId: string | null;
}) {
  const children = entries.filter((entry) => entry.parent_id === parentId);
  if (children.length === 0) {
    return null;
  }
  return (
    <ul class="mk-tree">
      {children.map((entry) => {
        const hasChildren = entries.some((e) => e.parent_id === entry.id);
        return (
          <li key={entry.id}>
            {hasChildren ? (
              <details open={parentId === null}>
                <summary>
                  <strong>{entry.name}</strong>
                </summary>
                <Tree entries={entries} parentId={entry.id} />
              </details>
            ) : (
              <span>
                <span
                  class="mk-dot"
                  style={{ background: domainColor(entry.subdomain_code) }}
                  title={entry.subdomain_code ?? "Not coded"}
                />
                {entry.name}
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
