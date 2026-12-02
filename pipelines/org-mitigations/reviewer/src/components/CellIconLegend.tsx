import { Group, Stack, Text } from "@mantine/core";
import { DECISIONS } from "@shared/judgements";
import { DECISION_ICONS } from "@/components/DecisionIcons";
import { OtherReviewersIcon } from "@/components/OtherReviewersIcon";

export function CellIconLegend() {
  return (
    <Stack gap={4}>
      <Text fw={600}>Icons show who has reviewed a cell</Text>
      <Group gap="xs" wrap="nowrap">
        <Group gap={4} wrap="nowrap">
          {DECISIONS.map((decision) => (
            <span key={decision} style={{ display: "flex" }}>
              {DECISION_ICONS[decision]}
            </span>
          ))}
        </Group>
        <Text>Your decision: yes, no or unsure</Text>
      </Group>
      <Group gap="xs" wrap="nowrap">
        <OtherReviewersIcon size={16} />
        <Text>Someone else has reviewed it</Text>
      </Group>
    </Stack>
  );
}
