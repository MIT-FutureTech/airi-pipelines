import {
  Anchor,
  AppShell,
  Box,
  Button,
  Group,
  Stack,
  Table,
  Text,
  Title,
} from "@mantine/core";
import { useHotkeys } from "@mantine/hooks";
import type { Judgement } from "@shared/judgements";
import { IconArrowLeft } from "@tabler/icons-react";
import { DECISION_ICONS } from "@/components/DecisionIcons";
import { EvidencePanel } from "@/components/EvidencePanel";
import { NotFound } from "@/components/NotFound";
import { OtherReviewersIcon } from "@/components/OtherReviewersIcon";
import { ProgressSummary } from "@/components/ProgressSummary";
import { ShortcutsHelp } from "@/components/ShortcutsHelp";
import {
  cellKey,
  cellQuotes,
  companiesWithMitigations,
  mitigationsByCell,
  quotesByMitigation,
} from "@/lib/cells";
import { codeSlug, fullLabel, TAXONOMY_LABELS } from "@/lib/codes";
import { DECISION_LABELS, emptyJudgement } from "@/lib/judgements";
import { classProgress, isComplete, isReviewed } from "@/lib/progress";
import { linkTo, navigate, type Route } from "@/lib/route";
import { shuffleCompanies } from "@/lib/shuffle";
import { STRENGTH_COLORS, STRENGTH_LABELS, strongest } from "@/lib/strength";
import type { Bundle, Code, Company, Mitigation, Quote } from "@/lib/types";
import type { JudgementStore } from "@/lib/useJudgements";

interface ClassPageProps {
  bundle: Bundle;
  code: Code;
  companyId: string | null;
  judgementStore: JudgementStore;
  otherReviewers: Map<string, number>;
}

export function ClassPage({
  bundle,
  code,
  companyId,
  judgementStore,
  otherReviewers,
}: ClassPageProps) {
  const cells = mitigationsByCell(bundle.mitigations, code.taxonomy);
  const quotes = quotesByMitigation(bundle.quotes);
  const documents = new Map(
    bundle.documents.map((document) => [document.document_id, document]),
  );
  const excerpts = new Map(
    bundle.excerpts.map((excerpt) => [excerpt.excerpt_id, excerpt]),
  );
  const companies = shuffleCompanies(
    companiesWithMitigations(bundle.companies, cells, code.record_id),
    code.record_id,
  );
  const { judgements, saveStatuses, change, save } = judgementStore;
  const route = (company: Company | null): Route => ({
    name: "class",
    taxonomy: code.taxonomy,
    codeSlug: codeSlug(code),
    companyId: company?.company_id ?? null,
  });
  const index = companies.findIndex(
    (company) => company.company_id === companyId,
  );
  const selected = index === -1 ? null : companies[index];
  const close = () => {
    if (selected !== null) {
      navigate(route(null), "push");
    }
  };
  useHotkeys([["Escape", close]], ["TEXTAREA"]);
  if (companyId !== null && selected === null) {
    return <NotFound />;
  }
  const mitigationsFor = (company: Company): Mitigation[] => {
    const mitigations = cells.get(cellKey(company.company_id, code.record_id));
    if (mitigations === undefined) {
      throw new Error(`${company.name} has no ${code.key} mitigations`);
    }
    return mitigations;
  };
  const otherReviewersFor = (company: Company): number =>
    otherReviewers.get(cellKey(company.company_id, code.record_id)) ?? 0;
  const judgementFor = (company: Company): Judgement =>
    judgements.get(cellKey(company.company_id, code.record_id)) ??
    emptyJudgement(company.company_id, code.record_id);

  const progress = classProgress(
    companies,
    code.record_id,
    judgements,
    otherReviewers,
  );
  const firstUnreviewed =
    companies.find(
      (company) =>
        !isReviewed(
          cellKey(company.company_id, code.record_id),
          judgements,
          otherReviewers,
        ),
    ) ?? null;
  const isPanelClosed = selected === null;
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
          <Group justify="space-between" wrap="nowrap">
            <Anchor {...linkTo({ name: "classes", taxonomy: code.taxonomy })}>
              <Group gap={4} wrap="nowrap">
                <IconArrowLeft size={18} />
                {`All ${TAXONOMY_LABELS[code.taxonomy].toLowerCase()}`}
              </Group>
            </Anchor>
            <ShortcutsHelp />
          </Group>
          <Title order={2}>{fullLabel(code)}</Title>
          <Text>{code.definition}</Text>
          {code.details !== null && (
            <Text style={{ whiteSpace: "pre-line" }}>{code.details}</Text>
          )}
          {companies.length === 0 ? (
            <Text fw={600}>No company has mitigations of this kind.</Text>
          ) : (
            <>
              <Group gap="sm">
                <Text fw={600}>Reviewed by the team</Text>
                <ProgressSummary progress={progress} />
              </Group>
              {isComplete(progress) && (
                <Text>
                  This class has reached its target. You can still review more
                  of its companies.
                </Text>
              )}
              <Text>
                The companies are in a random order that's the same for
                everyone. Work down from the top. Review next takes you to the
                first company nobody has reviewed yet.
              </Text>
              <Box>
                {firstUnreviewed === null ? (
                  <Button disabled>Every company has a review</Button>
                ) : (
                  <Button
                    component="a"
                    h="auto"
                    py={6}
                    styles={{ label: { whiteSpace: "normal" } }}
                    {...linkTo(route(firstUnreviewed))}
                  >
                    {`Review next: ${firstUnreviewed.name}`}
                  </Button>
                )}
              </Box>
              <Table>
                <Table.Thead>
                  <Table.Tr>
                    <Table.Th>Company</Table.Th>
                    <Table.Th>Strongest quote</Table.Th>
                    <Table.Th>Your decision</Table.Th>
                    <Table.Th ta="center">Other reviews</Table.Th>
                  </Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                  {companies.map((company) => (
                    <CompanyRow
                      key={company.company_id}
                      company={company}
                      quotes={cellQuotes(mitigationsFor(company), quotes)}
                      judgement={judgementFor(company)}
                      otherReviewers={otherReviewersFor(company)}
                      isSelected={company === selected}
                      route={route(company)}
                    />
                  ))}
                </Table.Tbody>
              </Table>
            </>
          )}
        </Stack>
      </AppShell.Main>
      <AppShell.Aside p="md">
        {selected !== null && (
          <EvidencePanel
            key={selected.company_id}
            selection={{
              company: selected,
              code,
              mitigations: mitigationsFor(selected),
            }}
            quotes={quotes}
            documents={documents}
            excerpts={excerpts}
            judgement={judgementFor(selected)}
            saveStatus={
              saveStatuses.get(cellKey(selected.company_id, code.record_id)) ??
              null
            }
            otherReviewers={otherReviewersFor(selected)}
            previousCompany={companies[index - 1] ?? null}
            nextCompany={companies[index + 1] ?? null}
            onSelectCompany={(company) => navigate(route(company), "replace")}
            onJudgementChange={change}
            onJudgementSave={(judgement) =>
              save(judgement, selected.name, code.key)
            }
            onClose={close}
          />
        )}
      </AppShell.Aside>
    </AppShell>
  );
}

interface CompanyRowProps {
  company: Company;
  quotes: Quote[];
  judgement: Judgement;
  otherReviewers: number;
  isSelected: boolean;
  route: Route;
}

// Keeps the open company's row in view as Previous and Next step through the
// list. Since the function never changes, React calls it only when a row
// becomes the open one.
function scrollIntoView(row: HTMLTableRowElement | null) {
  row?.scrollIntoView({ block: "nearest" });
}

function CompanyRow({
  company,
  quotes,
  judgement,
  otherReviewers,
  isSelected,
  route,
}: CompanyRowProps) {
  const strength = strongest(quotes);
  const { decision } = judgement;
  return (
    <Table.Tr
      ref={isSelected ? scrollIntoView : undefined}
      bg={isSelected ? "var(--mantine-primary-color-light)" : undefined}
    >
      <Table.Td>
        <Anchor
          fw={isSelected ? 700 : undefined}
          aria-current={isSelected ? "page" : undefined}
          {...linkTo(route)}
        >
          {company.name}
        </Anchor>
      </Table.Td>
      <Table.Td>
        <Text
          span
          px="xs"
          style={{ ...STRENGTH_COLORS[strength], borderRadius: 4 }}
        >
          {STRENGTH_LABELS[strength]}
        </Text>
      </Table.Td>
      <Table.Td>
        {decision !== null && (
          <Group gap={4} wrap="nowrap">
            {DECISION_ICONS[decision]}
            {DECISION_LABELS[decision]}
          </Group>
        )}
      </Table.Td>
      <Table.Td>
        {otherReviewers > 0 && (
          <Group gap={4} justify="center" wrap="nowrap">
            <OtherReviewersIcon size={20} />
            <Text fw={600}>{otherReviewers}</Text>
          </Group>
        )}
      </Table.Td>
    </Table.Tr>
  );
}
