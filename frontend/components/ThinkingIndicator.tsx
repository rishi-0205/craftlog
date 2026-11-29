import { UI } from "@/lib/strings";

const styles = {
  wrapper: "flex items-center gap-2",
  dots: "flex items-center gap-1",
  dot: "h-2 w-2 animate-dot-bounce rounded-pill bg-primary",
  dotDelayOne: "[animation-delay:120ms]",
  dotDelayTwo: "[animation-delay:240ms]",
  label: "type-chat text-muted",
} as const;

export function ThinkingIndicator() {
  return (
    <div className={styles.wrapper} role="status">
      <span className={styles.dots}>
        <span className={styles.dot} />
        <span className={`${styles.dot} ${styles.dotDelayOne}`} />
        <span className={`${styles.dot} ${styles.dotDelayTwo}`} />
      </span>
      <span className={styles.label}>{UI.thinking}</span>
    </div>
  );
}
