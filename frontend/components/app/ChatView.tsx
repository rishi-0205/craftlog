"use client";

import { useEffect, useRef } from "react";
import { AgentMessage } from "@/components/app/AgentMessage";
import { ThinkingIndicator } from "@/components/ThinkingIndicator";
import type { ChatMessage } from "@/lib/chat";

const styles = {
  viewport: "no-scrollbar min-h-0 flex-1 overflow-y-auto px-4 py-4",
  list: "flex flex-col gap-4",
  userRow: "flex justify-end",
  bubble:
    "type-chat max-w-[85%] whitespace-pre-line break-words rounded-bubble bg-inverse px-3 py-2.5 text-on-inverse",
  sentinel: "h-px w-full",
} as const;

type ChatViewProps = {
  messages: ChatMessage[];
  isThinking: boolean;
  onConfirm: (id: string, confirmed: boolean) => void;
};

export function ChatView({ messages, isThinking, onConfirm }: ChatViewProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages, isThinking]);

  return (
    <div className={styles.viewport}>
      <div className={styles.list} aria-live="polite">
        {messages.map((message) => {
          if (message.role === "user") {
            return message.text.trim() ? (
              <div key={message.id} className={styles.userRow}>
                <p lang={message.lang} className={styles.bubble}>
                  {message.text}
                </p>
              </div>
            ) : null;
          }
          if (!message.text.trim() && !message.jobCard) {
            return null;
          }
          return (
            <AgentMessage
              key={message.id}
              message={message}
              onConfirm={onConfirm}
            />
          );
        })}
        {isThinking ? <ThinkingIndicator /> : null}
        <div ref={bottomRef} className={styles.sentinel} />
      </div>
    </div>
  );
}
