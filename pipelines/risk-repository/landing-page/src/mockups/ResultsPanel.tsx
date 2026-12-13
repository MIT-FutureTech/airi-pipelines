import type { ComponentChildren } from "preact";
import { useRef, useState } from "preact/hooks";
import type { Risk } from "../search";
import {
  countPapers,
  DOMAIN_COLORS,
  ExampleList,
  type Model,
  pickExamples,
  UNCODED_COLOR,
} from "./shared";

const PAGE_SIZE = 10;
const PREVIEW_SIZE = 4;

interface ResultsPanelProps {
  model: Model;
  title: string;
  definition?: string;
  risks: Risk[];
  terms?: string[];
  /** Preview a spread of papers rather than the first few risks. */
  spread?: boolean;
  /** Shown instead of the bar of domains. */
  bar?: ComponentChildren;
  onClose?: () => void;
}

export function ResultsPanel({
  model,
  title,
  definition,
  risks,
  terms = [],
  spread = false,
  bar,
  onClose,
}: ResultsPanelProps) {
  const [expanded, setExpanded] = useState(false);
  const [page, setPage] = useState(0);
  const top = useRef<HTMLDivElement>(null);
  const pages = Math.ceil(risks.length / PAGE_SIZE);
  const preview = spread
    ? pickExamples(risks, PREVIEW_SIZE)
    : risks.slice(0, PREVIEW_SIZE);
  const shown = expanded
    ? risks.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)
    : preview;

  function goTo(next: number) {
    setPage(next);
    top.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  function collapse() {
    setExpanded(false);
    setPage(0);
    top.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  const fewer = (
    <button type="button" class="mk-button-link" onClick={collapse}>
      Show fewer
    </button>
  );

  return (
    <div class="mk-peek" ref={top}>
      <div class="mk-peek-head">
        <h4>{title}</h4>
        <span class="mk-head-actions">
          {expanded && fewer}
          {onClose && (
            <button type="button" class="mk-close" onClick={onClose}>
              Close
            </button>
          )}
        </span>
      </div>
      {definition && <p>{definition}</p>}
      <p class="mk-strong">
        {risks.length.toLocaleString()} risks from {countPapers(risks)}{" "}
        frameworks
      </p>
      {bar === undefined ? <DomainBar model={model} risks={risks} /> : bar}
      {risks.length === 0 ? (
        <p>No risks match. Try fewer words, or remove a filter.</p>
      ) : (
        <ExampleList risks={shown} terms={terms} />
      )}
      {expanded ? (
        <div class="mk-pager">
          <button
            type="button"
            class="rr-button"
            disabled={page === 0}
            onClick={() => goTo(page - 1)}
          >
            ‹ Previous
          </button>
          <span class="mk-strong">
            Page {page + 1} of {pages}
          </span>
          <button
            type="button"
            class="rr-button"
            disabled={page >= pages - 1}
            onClick={() => goTo(page + 1)}
          >
            Next ›
          </button>
          {fewer}
        </div>
      ) : (
        risks.length > preview.length && (
          <button
            type="button"
            class="mk-button-link mk-see-all"
            onClick={() => setExpanded(true)}
          >
            See all {risks.length.toLocaleString()} risks
          </button>
        )
      )}
    </div>
  );
}

function DomainBar({ model, risks }: { model: Model; risks: Risk[] }) {
  const parts = [
    ...model.data.domain_taxonomy.map((domain) => ({
      key: domain.code,
      label: domain.name,
      color: DOMAIN_COLORS[domain.code],
      count: risks.filter((r) => r.entry.domain_code === domain.code).length,
    })),
    {
      key: "none",
      label: "Not coded",
      color: UNCODED_COLOR,
      count: risks.filter((r) => r.entry.domain_code === null).length,
    },
  ].filter(({ count }) => count > 0);
  if (parts.length < 2) {
    return null;
  }
  return (
    <div class="mk-domain-bar">
      <span class="mk-bar mk-bar-tall">
        {parts.map(({ key, label, color, count }) => (
          <span
            key={key}
            title={`${label}: ${count}`}
            style={{ background: color, flexGrow: count }}
          />
        ))}
      </span>
      <span class="mk-legend">
        {parts.map(({ key, label, color, count }) => (
          <span key={key}>
            <span class="mk-dot" style={{ background: color }} />
            {label} <strong>{count}</strong>
          </span>
        ))}
      </span>
    </div>
  );
}
