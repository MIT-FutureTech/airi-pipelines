import { useEffect, useState } from "preact/hooks";
import { loadPageData, type PageData } from "./data";

export type PageDataState =
  | { status: "loading" }
  | { status: "loaded"; data: PageData }
  | { status: "failed"; error: Error };

export function usePageData(url: string): PageDataState {
  const [state, setState] = useState<PageDataState>({ status: "loading" });
  useEffect(() => {
    loadPageData(url).then(
      (data) => setState({ status: "loaded", data }),
      (error: Error) => setState({ status: "failed", error }),
    );
  }, [url]);
  return state;
}
