import { Chip } from "@/components/ui/Chip";
import type { MentorReplyData } from "@/lib/mentor-format";

const styles = {
  bubble:
    "flex max-w-[85%] flex-col gap-2 rounded-bubble bg-inverse px-3 py-2.5 text-on-inverse",
  summary: "type-chat font-serif italic break-words",
  caseCount: "type-chat text-muted break-words",
  steps: "flex flex-col gap-1",
  step: "type-chat break-words",
  parts: "flex flex-wrap gap-1.5 pt-1",
} as const;

type MentorReplyProps = {
  reply: MentorReplyData;
  lang?: string;
};

export function MentorReply({ reply, lang }: MentorReplyProps) {
  return (
    <div lang={lang} className={styles.bubble}>
      <p className={styles.summary}>{reply.summary}</p>

      {reply.caseCount ? (
        <p className={styles.caseCount}>{reply.caseCount}</p>
      ) : null}

      <ol className={styles.steps}>
        {reply.steps.map((step, index) => (
          <li key={`${index}-${step}`} className={styles.step}>
            {index + 1}. {step}
          </li>
        ))}
      </ol>

      {reply.parts.length > 0 ? (
        <div className={styles.parts}>
          {reply.parts.map((part, index) => (
            <Chip key={`${part}-${index}`}>{part}</Chip>
          ))}
        </div>
      ) : null}
    </div>
  );
}
