import { render } from "preact";
import { Database } from "./Database";
import { nameDownloads } from "./download";
import "./styles.css";
import { CausalTaxonomy, DomainTaxonomy } from "./Taxonomies";

for (const element of document.querySelectorAll<HTMLElement>(
  "[data-risk-repository]",
)) {
  const widget = element.dataset.riskRepository;
  const dataUrl = element.dataset.src;
  if (dataUrl === undefined) {
    throw new Error("A risk repository widget needs a data-src attribute");
  }
  element.classList.add("rr");
  if (widget === "database") {
    render(<Database dataUrl={dataUrl} />, element);
  } else if (widget === "causal-taxonomy") {
    render(<CausalTaxonomy dataUrl={dataUrl} />, element);
  } else if (widget === "domain-taxonomy") {
    render(<DomainTaxonomy dataUrl={dataUrl} />, element);
  } else {
    throw new Error(`Unknown risk repository widget: ${widget}`);
  }
}

nameDownloads(document);
