import { Alert, Anchor, Container, Stack, Text } from "@mantine/core";
import { linkTo } from "@/lib/route";

export function NotFound() {
  return (
    <Container size="md" py="md">
      <Alert color="red" title="Nothing to show">
        <Stack gap="xs">
          <Text inherit>The reviewer has no page at this address.</Text>
          <Anchor
            inherit
            {...linkTo({ name: "classes", taxonomy: "Practice" })}
          >
            Go to the list of practices
          </Anchor>
        </Stack>
      </Alert>
    </Container>
  );
}
