import { Alert, Loader } from "@mantine/core";
import { Suspense, use } from "react";
import { ErrorBoundary, type FallbackProps } from "react-error-boundary";
import { ClassListPage } from "@/components/ClassListPage";
import { ClassPage } from "@/components/ClassPage";
import { NotFound } from "@/components/NotFound";
import { TablePage } from "@/components/TablePage";
import { getBundle, getJudgements, getReviewCounts } from "@/lib/api";
import { findCode } from "@/lib/codes";
import { pagePath, useRoute } from "@/lib/route";
import { useJudgements } from "@/lib/useJudgements";
import { useOtherReviewers } from "@/lib/useOtherReviewers";

export function App() {
  return (
    <ErrorBoundary fallbackRender={renderError}>
      <Suspense fallback={<Loader m="xl" />}>
        <Reviewer />
      </Suspense>
    </ErrorBoundary>
  );
}

function Reviewer() {
  const bundleRequest = getBundle();
  const judgementsRequest = getJudgements();
  const reviewCountsRequest = getReviewCounts();
  const bundle = use(bundleRequest);
  const saved = use(judgementsRequest);
  const reviewCounts = use(reviewCountsRequest);
  const judgementStore = useJudgements(saved.judgements);
  const route = useRoute();
  const otherReviewers = useOtherReviewers(
    reviewCounts.counts,
    pagePath(route),
  );
  switch (route.name) {
    case "table":
      return (
        <TablePage
          bundle={bundle}
          judgementStore={judgementStore}
          otherReviewers={otherReviewers}
        />
      );
    case "classes":
      return (
        <ClassListPage
          bundle={bundle}
          taxonomy={route.taxonomy}
          judgements={judgementStore.judgements}
          otherReviewers={otherReviewers}
        />
      );
    case "class": {
      const code = findCode(bundle.codes, route.taxonomy, route.codeSlug);
      if (code === null) {
        return <NotFound />;
      }
      return (
        <ClassPage
          key={code.record_id}
          bundle={bundle}
          code={code}
          companyId={route.companyId}
          judgementStore={judgementStore}
          otherReviewers={otherReviewers}
        />
      );
    }
  }
}

function renderError({ error }: FallbackProps) {
  return (
    <Alert m="xl" color="red" title="Couldn't load data">
      {error instanceof Error ? error.message : String(error)}
    </Alert>
  );
}
