import { Button } from "@/components/ui/Button";
import type { SocketStatus } from "@/lib/useAgentSocket";
import { UI } from "@/lib/strings";

const styles = {
  bar: "flex min-h-12 shrink-0 items-center justify-center gap-3 px-4 text-center type-btn text-primary",
} as const;

type StatusBarProps = {
  status: SocketStatus;
  error: string | null;
  onRetry: () => void;
  voiceMissing?: boolean;
};

export function StatusBar({
  status,
  error,
  onRetry,
  voiceMissing = false,
}: StatusBarProps) {
  if (status === "connecting") {
    return (
      <div role="status" className={styles.bar}>
        <span>{UI.connecting}</span>
      </div>
    );
  }

  if (status === "reconnecting") {
    return (
      <div role="status" className={styles.bar}>
        <span>{UI.reconnecting}</span>
      </div>
    );
  }

  if (status === "failed") {
    return (
      <div role="status" className={styles.bar}>
        <span>{UI.offline}</span>
        <Button variant="ghost" size="sm" onClick={onRetry}>
          {UI.retry}
        </Button>
      </div>
    );
  }

  if (error) {
    return (
      <div role="status" className={styles.bar}>
        <span>{error}</span>
      </div>
    );
  }

  if (voiceMissing) {
    return (
      <div role="status" className={styles.bar}>
        <span>{UI.voiceMissing}</span>
      </div>
    );
  }

  return null;
}
