import { MentorReply } from "@/components/chat/MentorReply";
import { JobCard } from "@/components/JobCard";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Chip";
import type { ChatMessage } from "@/lib/chat";
import { parseMentorReply } from "@/lib/mentor-format";
import { UI } from "@/lib/strings";

const styles = {
  wrapper: "flex min-w-0 flex-col items-start gap-2",
  bubble:
    "type-chat max-w-[85%] whitespace-pre-line break-words rounded-bubble bg-inverse px-3 py-2.5 text-on-inverse",
  actions: "flex w-card-w max-w-full gap-2",
  action: "flex-1",
  saving: "type-btn text-muted",
} as const;

type AgentMessageProps = {
  message: ChatMessage;
  onConfirm: (id: string, confirmed: boolean) => void;
};

export function AgentMessage({ message, onConfirm }: AgentMessageProps) {
  const { cardStatus, jobCard } = message;
  const hasText = message.text.trim().length > 0;

  if (!hasText && !jobCard) {
    return null;
  }

  const mentorReply = hasText ? parseMentorReply(message.text) : null;

  return (
    <div className={styles.wrapper}>
      {hasText ? (
        mentorReply ? (
          <MentorReply reply={mentorReply} lang={message.lang} />
        ) : (
          <p lang={message.lang} className={styles.bubble}>
            {message.text}
          </p>
        )
      ) : null}

      {jobCard ? <JobCard jobCard={jobCard} /> : null}

      {jobCard && cardStatus === "open" ? (
        <div className={styles.actions}>
          <Button
            size="sm"
            className={styles.action}
            onClick={() => onConfirm(message.id, true)}
          >
            {UI.confirm}
          </Button>
          <Button
            size="sm"
            variant="outline"
            className={styles.action}
            onClick={() => onConfirm(message.id, false)}
          >
            {UI.reject}
          </Button>
        </div>
      ) : null}

      {cardStatus === "saving" ? (
        <p className={styles.saving}>{UI.saving}</p>
      ) : null}
      {cardStatus === "saved" ? <Chip tone="success">{UI.saved}</Chip> : null}
      {cardStatus === "redo" ? <Chip tone="neutral">{UI.redo}</Chip> : null}
    </div>
  );
}
