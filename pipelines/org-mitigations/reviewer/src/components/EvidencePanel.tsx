import {
  Anchor,
  AppShell,
  Box,
  Button,
  Checkbox,
  CloseButton,
  Group,
  Kbd,
  Mark,
  Paper,
  ScrollArea,
  Stack,
  Text,
  Title,
  useMantineTheme,
} from "@mantine/core";
import {
  type HotkeyItem,
  useDisclosure,
  useHotkeys,
  useMediaQuery,
} from "@mantine/hooks";
import type { Decision, Judgement } from "@shared/judgements";
import { useRef } from "react";
import { DecisionControls } from "@/components/DecisionControls";
import { type CellSelection, cellQuotes } from "@/lib/cells";
import { fullLabel } from "@/lib/codes";
import { formatDate } from "@/lib/dates";
import { highlightWindow } from "@/lib/highlight";
import {
  type DistinctQuote,
  distinctQuotes,
  isSupporting,
  toggleSupporting,
} from "@/lib/quotes";
import type { SaveStatus } from "@/lib/saving";
import { STRENGTH_COLORS, STRENGTH_LABELS } from "@/lib/strength";
import type {
  Company,
  CompanyDocument,
  Excerpt,
  Quote,
  Span,
} from "@/lib/types";

const CONTEXT_CHARACTERS = 300;
const QUOTE_SHORTCUTS = 9;
const PINNED_MIN_HEIGHT = "500px";
const CONTEXT_BORDER = {
  borderLeft: "3px solid var(--mantine-color-default-border)",
};
const FOOTER_BORDER = {
  borderTop: "1px solid var(--mantine-color-default-border)",
};

interface EvidencePanelProps {
  selection: CellSelection;
  quotes: Map<string, Quote[]>;
  documents: Map<string, CompanyDocument>;
  excerpts: Map<string, Excerpt>;
  judgement: Judgement;
  saveStatus: SaveStatus | null;
  otherReviewers: number;
  previousCompany: Company | null;
  nextCompany: Company | null;
  onSelectCompany: (company: Company) => void;
  onJudgementChange: (judgement: Judgement) => void;
  onJudgementSave: (judgement: Judgement) => void;
  onClose: () => void;
}

export function EvidencePanel({
  selection,
  quotes,
  documents,
  excerpts,
  judgement,
  saveStatus,
  otherReviewers,
  previousCompany,
  nextCompany,
  onSelectCompany,
  onJudgementChange,
  onJudgementSave,
  onClose,
}: EvidencePanelProps) {
  const { company, code, mitigations } = selection;
  const ordered = distinctQuotes(cellQuotes(mitigations, quotes));
  const commentRef = useRef<HTMLTextAreaElement>(null);
  const theme = useMantineTheme();
  const hasRoomToPin = useMediaQuery(
    `(min-width: ${theme.breakpoints.sm}) and (min-height: ${PINNED_MIN_HEIGHT})`,
    true,
    { getInitialValueInEffect: false },
  );
  const supporting = judgement.supportingQuoteRecordIds;
  const tick = (quote: DistinctQuote) => {
    onJudgementSave({
      ...judgement,
      supportingQuoteRecordIds: toggleSupporting(quote, supporting),
    });
  };
  const decide = (decision: Decision) => {
    onJudgementSave({ ...judgement, decision });
  };
  const step = (company: Company | null) => {
    if (company !== null) {
      onSelectCompany(company);
    }
  };
  const tickShortcuts = ordered
    .slice(0, QUOTE_SHORTCUTS)
    .map((quote, index): HotkeyItem => [String(index + 1), () => tick(quote)]);
  useHotkeys(
    [
      ["y", () => decide("yes")],
      ["n", () => decide("no")],
      ["u", () => decide("unsure")],
      ["j", () => step(nextCompany)],
      ["k", () => step(previousCompany)],
      ["c", () => commentRef.current?.focus()],
      ...tickShortcuts,
    ],
    ["TEXTAREA"],
  );
  useHotkeys([
    ["ArrowRight", () => step(nextCompany)],
    ["ArrowLeft", () => step(previousCompany)],
  ]);
  const heading = (
    <>
      <Group justify="space-between" align="flex-start" wrap="nowrap">
        <div>
          <Title order={3}>{company.name}</Title>
          <Text fw={600}>{fullLabel(code)}</Text>
        </div>
        <CloseButton aria-label="Close evidence" onClick={onClose} />
      </Group>
      <Text>{code.definition}</Text>
      <Text fw={600}>{formatQuoteCount(ordered.length)}</Text>
      {otherReviewers > 0 && (
        <Text>{`Also reviewed by ${formatOtherPeople(otherReviewers)}`}</Text>
      )}
    </>
  );
  const stepButtons = (
    <Group justify="space-between" wrap="nowrap">
      <StepButton
        label="Previous"
        company={previousCompany}
        onSelect={onSelectCompany}
      />
      <StepButton
        label="Next"
        company={nextCompany}
        onSelect={onSelectCompany}
      />
    </Group>
  );
  const quoteList = (
    <Stack gap="md">
      {ordered.map((quote, index) => (
        <QuoteBlock
          key={quote.shown.evidence_id}
          quote={quote}
          shortcut={index < QUOTE_SHORTCUTS ? String(index + 1) : null}
          documents={documents}
          excerpts={excerpts}
          isSupporting={isSupporting(quote, supporting)}
          onToggleSupporting={() => tick(quote)}
        />
      ))}
    </Stack>
  );
  const decisionControls = (
    <>
      <DecisionControls
        companyName={company.name}
        judgement={judgement}
        commentRef={commentRef}
        onChange={onJudgementChange}
        onSave={onJudgementSave}
      />
      {saveStatus !== null && <SaveStatusText status={saveStatus} />}
    </>
  );
  // Pinning the heading and decision around the quotes leaves them too little
  // room on a phone, held either way up, so there the panel scrolls as one.
  if (!hasRoomToPin) {
    return (
      <AppShell.Section
        grow
        component={ScrollArea}
        overscrollBehavior="contain"
      >
        <Stack>
          {heading}
          {quoteList}
          <Box pt="md" style={FOOTER_BORDER}>
            {decisionControls}
          </Box>
          {stepButtons}
        </Stack>
      </AppShell.Section>
    );
  }
  return (
    <>
      <AppShell.Section>
        <Stack>{heading}</Stack>
      </AppShell.Section>
      <AppShell.Section grow component={ScrollArea} mt="md">
        {quoteList}
      </AppShell.Section>
      <AppShell.Section mt="md" pt="md" style={FOOTER_BORDER}>
        <Stack>
          <div>{decisionControls}</div>
          {stepButtons}
        </Stack>
      </AppShell.Section>
    </>
  );
}

interface StepButtonProps {
  label: string;
  company: Company | null;
  onSelect: (company: Company) => void;
}

function StepButton({ label, company, onSelect }: StepButtonProps) {
  return (
    <Button
      variant="default"
      h="auto"
      py={6}
      disabled={company === null}
      styles={{ label: { whiteSpace: "normal" } }}
      onClick={() => {
        if (company !== null) {
          onSelect(company);
        }
      }}
    >
      {company === null ? label : `${label}: ${company.name}`}
    </Button>
  );
}

const SAVE_STATUS_TEXT: Record<SaveStatus, string> = {
  saving: "Saving…",
  saved: "Saved",
  failed: "Couldn't save your last change. Your next change will try again.",
};

function SaveStatusText({ status }: { status: SaveStatus }) {
  return (
    <Text mt="xs" c={status === "failed" ? "red" : undefined}>
      {SAVE_STATUS_TEXT[status]}
    </Text>
  );
}

interface QuoteBlockProps {
  quote: DistinctQuote;
  shortcut: string | null;
  documents: Map<string, CompanyDocument>;
  excerpts: Map<string, Excerpt>;
  isSupporting: boolean;
  onToggleSupporting: () => void;
}

function QuoteBlock({
  quote,
  shortcut,
  documents,
  excerpts,
  isSupporting,
  onToggleSupporting,
}: QuoteBlockProps) {
  const [isExpanded, { toggle }] = useDisclosure(false);
  const { shown, strength } = quote;
  const sources = quote.documentIds.map((documentId) => {
    const source = documents.get(documentId);
    if (source === undefined) {
      throw new Error(`Quote refers to unknown document ${documentId}`);
    }
    return source;
  });
  const excerpt = excerpts.get(shown.excerpt_id);
  if (excerpt === undefined) {
    throw new Error(`Quote refers to unknown excerpt ${shown.excerpt_id}`);
  }
  return (
    <Paper withBorder p="sm">
      <Stack gap="xs">
        <Group justify="space-between" align="flex-start" wrap="nowrap">
          <Stack gap={4}>
            {sources.map((source) => (
              <Text key={source.document_id}>
                <Anchor
                  href={source.link}
                  target="_blank"
                  rel="noopener noreferrer"
                  inherit
                >
                  {source.title}
                </Anchor>
                {`, ${source.doc_type}, ${formatDate(source.date, source.date_precision)}`}
              </Text>
            ))}
          </Stack>
          <Text
            px="xs"
            style={{ ...STRENGTH_COLORS[strength], borderRadius: 4 }}
          >
            {STRENGTH_LABELS[strength]}
          </Text>
        </Group>
        <Text>{`“${shown.quote}”`}</Text>
        <Group justify="space-between">
          <Anchor component="button" type="button" ta="left" onClick={toggle}>
            {isExpanded ? "Hide context" : "Show context"}
          </Anchor>
          <Group gap="xs" wrap="nowrap">
            {shortcut !== null && <Kbd visibleFrom="sm">{shortcut}</Kbd>}
            <Checkbox
              size="md"
              label="Supports the decision"
              checked={isSupporting}
              onChange={onToggleSupporting}
            />
          </Group>
        </Group>
        {isExpanded && (
          <ExcerptContext excerpt={excerpt} location={shown.location} />
        )}
      </Stack>
    </Paper>
  );
}

interface ExcerptContextProps {
  excerpt: Excerpt;
  location: Span | null;
}

function ExcerptContext({ excerpt, location }: ExcerptContextProps) {
  const [isWhole, { toggle }] = useDisclosure(false);
  if (location === null) {
    return (
      <Stack gap="xs" pl="sm" style={CONTEXT_BORDER}>
        <Text fs="italic">
          This quote wasn't found word for word in its excerpt, so the whole
          excerpt is shown.
        </Text>
        <Text>{excerpt.text}</Text>
        <PassageIds excerpt={excerpt} />
      </Stack>
    );
  }
  const fitsInWindow =
    location.start <= CONTEXT_CHARACTERS &&
    excerpt.text.length - location.end <= CONTEXT_CHARACTERS;
  const parts = highlightWindow(
    excerpt.text,
    location,
    isWhole ? excerpt.text.length : CONTEXT_CHARACTERS,
  );
  return (
    <Stack gap="xs" pl="sm" style={CONTEXT_BORDER}>
      <Text>
        {parts.before}
        <Mark color="yellow.1">{parts.highlight}</Mark>
        {parts.after}
      </Text>
      {!fitsInWindow && (
        <Anchor component="button" type="button" ta="left" onClick={toggle}>
          {isWhole ? "Show less of the excerpt" : "Show the whole excerpt"}
        </Anchor>
      )}
      <PassageIds excerpt={excerpt} />
    </Stack>
  );
}

function PassageIds({ excerpt }: { excerpt: Excerpt }) {
  const label = excerpt.passage_ids.length === 1 ? "Passage" : "Passages";
  return <Text>{`${label}: ${excerpt.passage_ids.join(", ")}`}</Text>;
}

function formatQuoteCount(count: number): string {
  return count === 1 ? "1 quote" : `${count} quotes`;
}

function formatOtherPeople(count: number): string {
  return count === 1 ? "1 other person" : `${count} other people`;
}
