import type { ReviewCount } from "@shared/judgements";
import { useEffect, useRef, useState } from "react";
import { fetchReviewCounts } from "@/lib/api";
import { otherReviewersByCell } from "@/lib/judgements";

// Other people keep reviewing while the reviewer is open, so their counts are
// fetched again on each new page.
export function useOtherReviewers(
  initial: ReviewCount[],
  page: string,
): Map<string, number> {
  const [otherReviewers, setOtherReviewers] = useState(() =>
    otherReviewersByCell(initial),
  );
  const fetchedFor = useRef(page);
  useEffect(() => {
    if (fetchedFor.current === page) {
      return;
    }
    fetchedFor.current = page;
    let isCurrent = true;
    fetchReviewCounts().then(
      (response) => {
        if (isCurrent) {
          setOtherReviewers(otherReviewersByCell(response.counts));
        }
      },
      (error: unknown) => {
        console.error("Couldn't fetch other people's review counts", error);
      },
    );
    return () => {
      isCurrent = false;
    };
  }, [page]);
  return otherReviewers;
}
