"use client";

import { IconButton } from "@/components/ui/IconButton";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { NewSession, Speaker, SpeakerOff } from "@/components/ui/icons";
import { ModeSwitch } from "@/components/shell/ModeSwitch";
import type { ChatMode } from "@/components/shell/ModeSwitch";
import { UI } from "@/lib/strings";

const styles = {
  header:
    "flex h-[calc(3.5rem_+_16px)] shrink-0 items-center justify-between bg-bg px-4 pt-[16px]",
  actions: "flex items-center gap-2",
  round: "hit-area flex h-avatar w-avatar shrink-0 items-center justify-center rounded-pill transition-transform duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg",
  enabled: "cursor-pointer bg-inverse text-on-inverse active:scale-[0.98]",
  disabled: "cursor-not-allowed bg-surface text-muted",
  icon: "h-4 w-4",
} as const;

type TopBarProps = {
  mode: ChatMode;
  onChange: (mode: ChatMode) => void;
  unread: Record<ChatMode, boolean>;
  muted?: boolean;
  onToggleMute?: () => void;
  onNewSessionPress: () => void;
  newSessionDisabled?: boolean;
};

export function TopBar({
  mode,
  onChange,
  unread,
  muted = false,
  onToggleMute,
  onNewSessionPress,
  newSessionDisabled = false,
}: TopBarProps) {
  return (
    <header className={styles.header}>
      <ModeSwitch mode={mode} onChange={onChange} unread={unread} />
      <div className={styles.actions}>
        <IconButton
          size="sm"
          aria-label={muted ? UI.unmute : UI.mute}
          aria-pressed={muted}
          onClick={onToggleMute}
        >
          {muted ? <SpeakerOff /> : <Speaker />}
        </IconButton>
        <ThemeToggle />
        <button
          type="button"
          aria-label={UI.newSession}
          disabled={newSessionDisabled}
          className={`${styles.round} ${
            newSessionDisabled ? styles.disabled : styles.enabled
          }`}
          onClick={onNewSessionPress}
        >
          <NewSession className={styles.icon} />
        </button>
      </div>
    </header>
  );
}
