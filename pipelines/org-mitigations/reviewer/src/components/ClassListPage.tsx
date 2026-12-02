import {
  Anchor,
  Container,
  Group,
  SegmentedControl,
  Stack,
  Table,
  Text,
  Title,
} from "@mantine/core";
import type { Judgement } from "@shared/judgements";
import { IconTable } from "@tabler/icons-react";
import { ProgressSummary } from "@/components/ProgressSummary";
import { companiesWithMitigations, mitigationsByCell } from "@/lib/cells";
import {
  codeGroups,
  codeSlug,
  fullLabel,
  parseTaxonomy,
  TAXONOMIES,
  TAXONOMY_LABELS,
} from "@/lib/codes";
import {
  type ClassProgress,
  classProgress,
  TARGET_COMPANIES,
} from "@/lib/progress";
import { linkTo, navigate } from "@/lib/route";
import type { Bundle, Code, Taxonomy } from "@/lib/types";

interface ClassListPageProps {
  bundle: Bundle;
  taxonomy: Taxonomy;
  judgements: Map<string, Judgement>;
  otherReviewers: Map<string, number>;
}

export function ClassListPage({
  bundle,
  taxonomy,
  judgements,
  otherReviewers,
}: ClassListPageProps) {
  const cells = mitigationsByCell(bundle.mitigations, taxonomy);
  const groups = codeGroups(bundle.codes, taxonomy);
  return (
    <Container size="md" py="md">
      <Stack>
        <Anchor {...linkTo({ name: "table" })}>
          <Group gap={4} wrap="nowrap">
            <IconTable size={18} />
            See every class side by side in a table
          </Group>
        </Anchor>
        <Title order={2}>Organization Mitigations Reviewer</Title>
        <Text>
          {`Each class needs ${TARGET_COMPANIES} of its companies reviewed by someone on the team, or all of them if it has fewer. Pick a class that isn't finished, then review companies from the top of its list.`}
        </Text>
        <SegmentedControl
          aria-label="Taxonomy"
          data={TAXONOMIES.map((value) => ({
            value,
            label: TAXONOMY_LABELS[value],
          }))}
          value={taxonomy}
          onChange={(value) =>
            navigate(
              { name: "classes", taxonomy: parseTaxonomy(value) },
              "push",
            )
          }
        />
        <Table>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Class</Table.Th>
              <Table.Th>Reviewed</Table.Th>
              <Table.Th ta="right">Companies</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {groups.flatMap((group) => [
              group.name !== null && (
                <Table.Tr key={group.name}>
                  <Table.Th colSpan={3} pt="lg">
                    {group.name}
                  </Table.Th>
                </Table.Tr>
              ),
              ...group.codes.map((code) => {
                const companies = companiesWithMitigations(
                  bundle.companies,
                  cells,
                  code.record_id,
                );
                return (
                  <ClassRow
                    key={code.record_id}
                    code={code}
                    companyCount={companies.length}
                    progress={classProgress(
                      companies,
                      code.record_id,
                      judgements,
                      otherReviewers,
                    )}
                  />
                );
              }),
            ])}
          </Table.Tbody>
        </Table>
      </Stack>
    </Container>
  );
}

interface ClassRowProps {
  code: Code;
  companyCount: number;
  progress: ClassProgress;
}

function ClassRow({ code, companyCount, progress }: ClassRowProps) {
  return (
    <Table.Tr>
      <Table.Td>
        <Anchor
          {...linkTo({
            name: "class",
            taxonomy: code.taxonomy,
            codeSlug: codeSlug(code),
            companyId: null,
          })}
        >
          {fullLabel(code)}
        </Anchor>
      </Table.Td>
      <Table.Td>
        <ProgressSummary progress={progress} />
      </Table.Td>
      <Table.Td ta="right">{companyCount}</Table.Td>
    </Table.Tr>
  );
}
