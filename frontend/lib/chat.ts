import { CONFIG } from "@/lib/config";
import type { JobCardPayload } from "@/lib/types";

export type CardStatus = "open" | "saving" | "saved" | "redo";

export type ChatMessage = {
  id: string;
  role: "user" | "agent";
  text: string;
  lang?: string;
  jobCard?: JobCardPayload;
  cardStatus?: CardStatus;
};

export function userMessage(text: string): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role: "user",
    text,
    lang: CONFIG.DEFAULT_LANG,
  };
}

export function agentMessage(
  text: string,
  jobCard?: JobCardPayload,
  lang?: string,
): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role: "agent",
    text,
    lang: lang ?? CONFIG.DEFAULT_LANG,
    ...(jobCard ? { jobCard, cardStatus: "open" as const } : {}),
  };
}
