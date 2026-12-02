import { Alert, Loader } from "@mantine/core";
import { Suspense, use } from "react";
import { ErrorBoundary, type FallbackProps } from "react-error-boundary";
import { TablePage } from "@/components/TablePage";
import { getBundle, getJudgements } from "@/lib/api";
import { useJudgements } from "@/lib/useJudgements";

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
  const bundle = use(bundleRequest);
  const saved = use(judgementsRequest);
  const judgementStore = useJudgements(saved.judgements);
  return <TablePage bundle={bundle} judgementStore={judgementStore} />;
}

function renderError({ error }: FallbackProps) {
  return (
    <Alert m="xl" color="red" title="Couldn't load data">
      {error instanceof Error ? error.message : String(error)}
    </Alert>
  );
}
