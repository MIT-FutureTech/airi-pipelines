import {
  Group,
  Stack,
  Table,
  Text,
  Tooltip,
  UnstyledButton,
} from "@mantine/core";
import type { Decision, Judgement } from "@shared/judgements";
import type { CSSProperties } from "react";
import { DECISION_ICONS } from "@/components/DecisionIcons";
import { type CellSelection, cellKey, cellQuotes } from "@/lib/cells";
import { type CodeGroup, fullLabel, shortLabel } from "@/lib/codes";
import { DECISION_LABELS } from "@/lib/judgements";
import { distinctQuotes } from "@/lib/quotes";
import { STRENGTH_COLORS, strongest } from "@/lib/strength";
import type { Code, Company, Mitigation, Quote } from "@/lib/types";

// Collapsed table borders don't move with a sticky cell, so the column draws
// its own edge.
const COMPANY_COLUMN: CSSProperties = {
  position: "sticky",
  left: 0,
  zIndex: 1,
  backgroundColor: "var(--mantine-color-body)",
  boxShadow: "inset -1px 0 0 var(--table-border-color)",
};

interface EvidenceGridProps {
  companies: Company[];
  groups: CodeGroup[];
  cells: Map<string, Mitigation[]>;
  quotes: Map<string, Quote[]>;
  judgements: Map<string, Judgement>;
  otherReviewers: Map<string, number>;
  selection: CellSelection | null;
  onSelect: (selection: CellSelection) => void;
}

export function EvidenceGrid({
  companies,
  groups,
  cells,
  quotes,
  judgements,
  otherReviewers,
  selection,
  onSelect,
}: EvidenceGridProps) {
  const codes = groups.flatMap((group) => group.codes);
  const isGrouped = groups.some((group) => group.name !== null);
  return (
    <Table.ScrollContainer minWidth={1100}>
      <Table withTableBorder withColumnBorders>
        <Table.Thead>
          {isGrouped && (
            <Table.Tr>
              <Table.Th rowSpan={2} style={COMPANY_COLUMN}>
                Company
              </Table.Th>
              {groups.map((group) => (
                <Table.Th
                  key={group.codes[0].record_id}
                  colSpan={group.codes.length}
                  ta="center"
                >
                  {group.name}
                </Table.Th>
              ))}
            </Table.Tr>
          )}
          <Table.Tr>
            {!isGrouped && <Table.Th style={COMPANY_COLUMN}>Company</Table.Th>}
            {codes.map((code) => (
              <Tooltip
                key={code.record_id}
                label={<CodeDefinition code={code} />}
                events={{ hover: true, focus: false, touch: true }}
                multiline
                w={{ base: 280, xs: 360 }}
              >
                <Table.Th fw="normal">{shortLabel(code)}</Table.Th>
              </Tooltip>
            ))}
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {companies.map((company) => (
            <Table.Tr key={company.company_id}>
              <Table.Th scope="row" style={COMPANY_COLUMN}>
                {company.name}
              </Table.Th>
              {codes.map((code) => {
                const key = cellKey(company.company_id, code.record_id);
                const mitigations = cells.get(key);
                return (
                  <GridCell
                    key={code.record_id}
                    mitigations={mitigations}
                    quotes={
                      mitigations === undefined
                        ? []
                        : cellQuotes(mitigations, quotes)
                    }
                    decision={judgements.get(key)?.decision ?? null}
                    otherReviewers={otherReviewers.get(key) ?? 0}
                    isSelected={
                      selection?.company.company_id === company.company_id &&
                      selection.code.record_id === code.record_id
                    }
                    onSelect={(selected) =>
                      onSelect({ company, code, mitigations: selected })
                    }
                  />
                );
              })}
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </Table.ScrollContainer>
  );
}

const SELECTED_OUTLINE = "inset 0 0 0 3px currentColor";
const OTHERS_MARK: CSSProperties = {
  position: "absolute",
  top: 0,
  right: 0,
  borderTop: "10px solid currentColor",
  borderLeft: "10px solid transparent",
  pointerEvents: "none",
};

interface GridCellProps {
  mitigations: Mitigation[] | undefined;
  quotes: Quote[];
  decision: Decision | null;
  otherReviewers: number;
  isSelected: boolean;
  onSelect: (mitigations: Mitigation[]) => void;
}

function GridCell({
  mitigations,
  quotes,
  decision,
  otherReviewers,
  isSelected,
  onSelect,
}: GridCellProps) {
  if (mitigations === undefined) {
    return <Table.Td />;
  }
  const strength = strongest(quotes);
  const quoteCount = distinctQuotes(quotes).length;
  const count = quoteCount === 1 ? "1 quote" : `${quoteCount} quotes`;
  const decided =
    decision === null ? "undecided" : `decided ${DECISION_LABELS[decision]}`;
  const others =
    otherReviewers === 0
      ? ""
      : `, also reviewed by ${otherReviewers === 1 ? "1 other person" : `${otherReviewers} other people`}`;
  return (
    <Table.Td
      p={0}
      style={{
        ...STRENGTH_COLORS[strength],
        position: "relative",
        boxShadow: isSelected ? SELECTED_OUTLINE : undefined,
      }}
    >
      <UnstyledButton
        w="100%"
        py="xs"
        fz="sm"
        aria-pressed={isSelected}
        aria-label={`${count}, strongest quote ${strength}, ${decided}${others}`}
        onClick={() => onSelect(mitigations)}
      >
        <Group gap={4} justify="center" wrap="nowrap">
          {quoteCount}
          {decision !== null && DECISION_ICONS[decision]}
        </Group>
      </UnstyledButton>
      {otherReviewers > 0 && <span style={OTHERS_MARK} />}
    </Table.Td>
  );
}

function CodeDefinition({ code }: { code: Code }) {
  return (
    <Stack gap={4}>
      <Text fw={600}>{fullLabel(code)}</Text>
      <Text>{code.definition}</Text>
      {code.details !== null && (
        <Text style={{ whiteSpace: "pre-line" }}>{code.details}</Text>
      )}
    </Stack>
  );
}
