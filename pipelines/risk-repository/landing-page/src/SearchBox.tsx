const TOPICS = [
  "deepfake",
  "job",
  "election",
  "child",
  "agent",
  "surveillance",
  "bias",
  "weapon",
];

interface SearchBoxProps {
  query: string;
  onSearch: (query: string) => void;
}

export function SearchBox({ query, onSearch }: SearchBoxProps) {
  return (
    <div class="rr-search">
      <label class="rr-search-label" for="rr-search-input">
        Search the risks
      </label>
      <input
        id="rr-search-input"
        type="search"
        class="rr-input"
        placeholder="For example: deepfake, privacy, jobs"
        value={query}
        onInput={(event) => onSearch(event.currentTarget.value)}
      />
      {query === "" && (
        <div class="rr-topics">
          <span>Try:</span>
          {TOPICS.map((topic) => (
            <button
              key={topic}
              type="button"
              class="rr-chip"
              onClick={() => onSearch(topic)}
            >
              {topic}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
