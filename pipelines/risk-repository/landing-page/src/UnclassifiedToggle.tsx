interface UnclassifiedToggleProps {
  count: number;
  shown: boolean;
  onToggle: () => void;
}

/** Says how many matching risks lack a classification, and shows or hides them. */
export function UnclassifiedToggle({
  count,
  shown,
  onToggle,
}: UnclassifiedToggleProps) {
  if (count === 0) {
    return null;
  }
  return (
    <p class="rr-unclassified">
      {shown ? "Including" : "Hiding"} {count.toLocaleString()}{" "}
      {count === 1 ? "risk that is" : "risks that are"} missing a domain or
      causal classification.{" "}
      <button type="button" class="rr-link" onClick={onToggle}>
        {shown ? "Hide them" : "Show them"}
      </button>
    </p>
  );
}
