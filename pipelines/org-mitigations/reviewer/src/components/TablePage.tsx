import {
  Anchor,
  AppShell,
  Group,
  SegmentedControl,
  Stack,
  Text,
  Title,
} from "@mantine/core";
import { useHotkeys } from "@mantine/hooks";
import { IconArrowLeft } from "@tabler/icons-react";
import { useState } from "react";
import { CellIconLegend } from "@/components/CellIconLegend";
import { EvidenceGrid } from "@/components/EvidenceGrid";
import { EvidencePanel } from "@/components/EvidencePanel";
import { ShortcutsHelp } from "@/components/ShortcutsHelp";
import { StrengthLegend } from "@/components/StrengthLegend";
import {
  type CellSelection,
  cellKey,
  type Direction,
  mitigationsByCell,
  nextCompanyWithMitigations,
  quotesByMitigation,
} from "@/lib/cells";
import {
  codeGroups,
  parseTaxonomy,
  TAXONOMIES,
  TAXONOMY_LABELS,
} from "@/lib/codes";
import { emptyJudgement } from "@/lib/judgements";
import { linkTo } from "@/lib/route";
import type { Bundle, Company, Taxonomy } from "@/lib/types";
import type { JudgementStore } from "@/lib/useJudgements";

interface TablePageProps {
  bundle: Bundle;
  judgementStore: JudgementStore;
  otherReviewers: Map<string, number>;
}

export function TablePage({
  bundle,
  judgementStore,
  otherReviewers,
}: TablePageProps) {
  const [taxonomy, setTaxonomy] = useState<Taxonomy>("Domain");
  const cells = mitigationsByCell(bundle.mitigations, taxonomy);
  const quotes = quotesByMitigation(bundle.quotes);
  const groups = codeGroups(bundle.codes, taxonomy);
  const documents = new Map(
    bundle.documents.map((document) => [document.document_id, document]),
  );
  const excerpts = new Map(
    bundle.excerpts.map((excerpt) => [excerpt.excerpt_id, excerpt]),
  );
  const [selection, setSelection] = useState<CellSelection | null>(null);
  const { judgements, saveStatuses, change, save } = judgementStore;
  useHotkeys([["Escape", () => setSelection(null)]], ["TEXTAREA"]);

  const neighbour = (direction: Direction) =>
    selection &&
    nextCompanyWithMitigations(
      bundle.companies,
      cells,
      selection.company.company_id,
      selection.code.record_id,
      direction,
    );
  const selectCompany = (company: Company) => {
    if (selection === null) {
      return;
    }
    const mitigations = cells.get(
      cellKey(company.company_id, selection.code.record_id),
    );
    if (mitigations === undefined) {
      throw new Error(
        `${company.name} has no ${selection.code.key} mitigations`,
      );
    }
    setSelection({ company, code: selection.code, mitigations });
  };

  const selectedKey =
    selection &&
    cellKey(selection.company.company_id, selection.code.record_id);
  const isPanelClosed = selection === null;
  return (
    <AppShell
      padding="md"
      aside={{
        width: 560,
        breakpoint: "md",
        collapsed: { desktop: isPanelClosed, mobile: isPanelClosed },
      }}
    >
      <AppShell.Main>
        <Stack>
          <Anchor {...linkTo({ name: "classes", taxonomy })}>
            <Group gap={4} wrap="nowrap">
              <IconArrowLeft size={18} />
              {`All ${TAXONOMY_LABELS[taxonomy].toLowerCase()}`}
            </Group>
          </Anchor>
          <Group gap="md" wrap="nowrap">
            <Title order={2}>Organization Mitigations Reviewer</Title>
            <ShortcutsHelp />
          </Group>
          <Text>
            Click a shaded cell to see the quotes behind it, then record your
            judgement.
          </Text>
          <Group align="flex-start" gap="xl">
            <StrengthLegend />
            <CellIconLegend />
          </Group>
          <SegmentedControl
            aria-label="Taxonomy"
            data={TAXONOMIES.map((value) => ({
              value,
              label: TAXONOMY_LABELS[value],
            }))}
            value={taxonomy}
            onChange={(value) => {
              setTaxonomy(parseTaxonomy(value));
              setSelection(null);
            }}
          />
          <EvidenceGrid
            companies={bundle.companies}
            groups={groups}
            cells={cells}
            quotes={quotes}
            judgements={judgements}
            otherReviewers={otherReviewers}
            selection={selection}
            onSelect={setSelection}
          />
        </Stack>
      </AppShell.Main>
      <AppShell.Aside p="md">
        {selection !== null && selectedKey !== null && (
          <EvidencePanel
            key={selectedKey}
            selection={selection}
            quotes={quotes}
            documents={documents}
            excerpts={excerpts}
            judgement={
              judgements.get(selectedKey) ??
              emptyJudgement(
                selection.company.company_id,
                selection.code.record_id,
              )
            }
            saveStatus={saveStatuses.get(selectedKey) ?? null}
            otherReviewers={otherReviewers.get(selectedKey) ?? 0}
            previousCompany={neighbour("previous")}
            nextCompany={neighbour("next")}
            onSelectCompany={selectCompany}
            onJudgementChange={change}
            onJudgementSave={(judgement) =>
              save(judgement, selection.company.name, selection.code.key)
            }
            onClose={() => setSelection(null)}
          />
        )}
      </AppShell.Aside>
    </AppShell>
  );
}
