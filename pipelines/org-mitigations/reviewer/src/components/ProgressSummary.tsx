import { Group, Progress, Text } from "@mantine/core";
import { IconCircleCheck } from "@tabler/icons-react";
import { type ClassProgress, isComplete } from "@/lib/progress";

export function ProgressSummary({ progress }: { progress: ClassProgress }) {
  const { reviewed, target } = progress;
  if (target === 0) {
    return <Text>Nothing to review</Text>;
  }
  const isDone = isComplete(progress);
  return (
    <Group gap="xs" wrap="nowrap">
      <Progress
        w={80}
        size="lg"
        color={isDone ? "green" : "blue"}
        value={Math.min(100, (100 * reviewed) / target)}
        aria-hidden
      />
      <Text fw={isDone ? 700 : undefined} style={{ whiteSpace: "nowrap" }}>
        {`${reviewed} of ${target}`}
      </Text>
      {isDone && (
        <IconCircleCheck
          aria-label="Complete"
          color="var(--mantine-color-green-filled)"
        />
      )}
    </Group>
  );
}
