import { usePageData } from "./usePageData";

export function Database({ dataUrl }: { dataUrl: string }) {
  const state = usePageData(dataUrl);
  if (state.status === "loading") {
    return <p class="rr-status">Loading the database…</p>;
  }
  if (state.status === "failed") {
    return <p class="rr-status">Sorry, the database could not be loaded.</p>;
  }
  const { documents, entries } = state.data;
  const risks = entries.filter((entry) => entry.is_risk).length;
  return (
    <p class="rr-status">
      {risks.toLocaleString()} risks from {documents.length} documents
    </p>
  );
}
