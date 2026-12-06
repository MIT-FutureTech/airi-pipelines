import type { Decision } from "@shared/judgements";
import { IconCheck, IconQuestionMark, IconX } from "@tabler/icons-react";
import type { ReactNode } from "react";

const ICON_SIZE = 16;
const ICON_STROKE = 2.5;

export const DECISION_ICONS: Record<Decision, ReactNode> = {
  yes: <IconCheck size={ICON_SIZE} stroke={ICON_STROKE} />,
  no: <IconX size={ICON_SIZE} stroke={ICON_STROKE} />,
  unsure: <IconQuestionMark size={ICON_SIZE} stroke={ICON_STROKE} />,
};
