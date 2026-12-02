import {
  Anchor,
  Container,
  SegmentedControl,
  Stack,
  Table,
  Text,
  Title,
} from "@mantine/core";
import { companiesWithMitigations, mitigationsByCell } from "@/lib/cells";
import {
  codeGroups,
  codeSlug,
  fullLabel,
  parseTaxonomy,
  TAXONOMIES,
  TAXONOMY_LABELS,
} from "@/lib/codes";
import { linkTo, navigate } from "@/lib/route";
import type { Bundle, Taxonomy } from "@/lib/types";

interface ClassListPageProps {
  bundle: Bundle;
  taxonomy: Taxonomy;
}

export function ClassListPage({ bundle, taxonomy }: ClassListPageProps) {
  const cells = mitigationsByCell(bundle.mitigations, taxonomy);
  const groups = codeGroups(bundle.codes, taxonomy);
  return (
    <Container size="md" py="md">
      <Stack>
        <Title order={2}>Organization Mitigations Reviewer</Title>
        <Text>Pick a class to review some of its companies.</Text>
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
              <Table.Th ta="right">Companies</Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {groups.flatMap((group) => [
              group.name !== null && (
                <Table.Tr key={group.name}>
                  <Table.Th colSpan={2} pt="lg">
                    {group.name}
                  </Table.Th>
                </Table.Tr>
              ),
              ...group.codes.map((code) => (
                <Table.Tr key={code.record_id}>
                  <Table.Td>
                    <Anchor
                      {...linkTo({
                        name: "class",
                        taxonomy,
                        codeSlug: codeSlug(code),
                        companyId: null,
                      })}
                    >
                      {fullLabel(code)}
                    </Anchor>
                  </Table.Td>
                  <Table.Td ta="right">
                    {
                      companiesWithMitigations(
                        bundle.companies,
                        cells,
                        code.record_id,
                      ).length
                    }
                  </Table.Td>
                </Table.Tr>
              )),
            ])}
          </Table.Tbody>
        </Table>
        <Anchor {...linkTo({ name: "table" })}>
          See every class side by side in a table
        </Anchor>
      </Stack>
    </Container>
  );
}
