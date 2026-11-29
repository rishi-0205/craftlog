import type { JobCardPayload } from "@/lib/types";

export type CardStatus = "open" | "saved" | "redo";

export type ChatMessage = {
  id: string;
  role: "user" | "agent";
  text: string;
  lang?: string;
  jobCard?: JobCardPayload;
  cardStatus?: CardStatus;
};

export function userMessage(text: string): ChatMessage {
  return { id: crypto.randomUUID(), role: "user", text, lang: "hi-IN" };
}

export function agentMessage(
  text: string,
  jobCard?: JobCardPayload,
): ChatMessage {
  return {
    id: crypto.randomUUID(),
    role: "agent",
    text,
    lang: "hi-IN",
    ...(jobCard ? { jobCard, cardStatus: "open" as const } : {}),
  };
}

export function countAgentTurns(messages: ChatMessage[]): number {
  return messages.filter((message) => message.role === "agent").length;
}
