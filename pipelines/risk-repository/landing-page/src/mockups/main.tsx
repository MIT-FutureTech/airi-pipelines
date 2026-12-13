import type { FunctionComponent } from "preact";
import { render } from "preact";
import { useMemo } from "preact/hooks";
import "../styles.css";
import { usePageData } from "../usePageData";
import "./mockups.css";
import { Combined } from "./Combined";
import { Coverage } from "./Coverage";
import { FrameworkShelf } from "./FrameworkShelf";
import { RandomRisk } from "./RandomRisk";
import { SearchFrontDoor } from "./SearchFrontDoor";
import { Sentence } from "./Sentence";
import { Separate } from "./Separate";
import { buildModel, type Model } from "./shared";
import { TaxonomyMap } from "./TaxonomyMap";
import { Treemap } from "./Treemap";

const MOCKUPS: {
  id: string;
  title: string;
  idea: string;
  component: FunctionComponent<{ model: Model }>;
}[] = [
  {
    id: "separate",
    title: "A. Separate widgets, each with its own results panel",
    idea: "The search, the causal map and the domain map each sit in their own section of the page. Each opens the same kind of panel right below what you clicked.",
    component: Separate,
  },
  {
    id: "combined",
    title: "B. One widget with one results panel",
    idea: "The search and both maps are filters that combine. The results sit beside them on a wide screen, and below them on a phone.",
    component: Combined,
  },
  {
    id: "sentence",
    title: "C. One widget, filters as a sentence",
    idea: "The filters read as a sentence, with one choice in each slot. The results sit right below, and their breakdown by domain doubles as a way to narrow them.",
    component: Sentence,
  },
  {
    id: "map",
    title: "1. Taxonomy map with a peek",
    idea: "Both taxonomies as boxes with counts. Clicking a box shows its definition and a few example risks, with a link to see them all.",
    component: TaxonomyMap,
  },
  {
    id: "search",
    title: "3. Search as the front door",
    idea: "One large search box with suggested topics. It shows the top five matches, highlighted, and how the matches spread across domains.",
    component: SearchFrontDoor,
  },
  {
    id: "shelf",
    title: "4. A shelf of frameworks",
    idea: "Each source paper as a card with its domain mix. Opening one shows the paper's own taxonomy as a tree.",
    component: FrameworkShelf,
  },
  {
    id: "coverage",
    title: "5. Coverage as a finding",
    idea: "Subdomains ranked by how many frameworks mention them: where frameworks agree, and what they overlook.",
    component: Coverage,
  },
  {
    id: "treemap",
    title: "6. A treemap",
    idea: "Domains and subdomains as boxes sized by their number of risks.",
    component: Treemap,
  },
  {
    id: "random",
    title: "7. A random risk",
    idea: "One risk at a time, as a teaser.",
    component: RandomRisk,
  },
];

const SHORTLIST = new Set(["separate", "combined", "sentence"]);

const visibleMockups = import.meta.env.DEV
  ? MOCKUPS
  : MOCKUPS.filter(({ id }) => SHORTLIST.has(id));

function Mockups() {
  const state = usePageData("landing-page.json");
  const model = useMemo(
    () => (state.status === "loaded" ? buildModel(state.data) : null),
    [state],
  );
  if (model === null) {
    return <p class="rr-status">Loading…</p>;
  }
  return (
    <>
      <nav class="mk-nav">
        {visibleMockups.map(({ id, title }) => (
          <a key={id} href={`#${id}`}>
            {title}
          </a>
        ))}
      </nav>
      {visibleMockups.map(({ id, title, idea, component: Mockup }) => (
        <section key={id} id={id} class="mk-section">
          <h2>{title}</h2>
          <p>{idea}</p>
          <Mockup model={model} />
        </section>
      ))}
    </>
  );
}

const root = document.getElementById("mockups");
if (root === null) {
  throw new Error("The mockups page needs an element with id mockups");
}
root.classList.add("rr");
render(<Mockups />, root);
