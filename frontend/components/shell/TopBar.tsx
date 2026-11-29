"use client";

import { Avatar } from "@/components/ui/Avatar";
import { IconButton } from "@/components/ui/IconButton";
import { Speaker, SpeakerOff } from "@/components/ui/icons";
import { ModeSwitch } from "@/components/shell/ModeSwitch";
import type { ChatMode } from "@/components/shell/ModeSwitch";
import { UI } from "@/lib/strings";
import { THEME_STORAGE_KEY } from "@/lib/theme";
import type { ThemeName } from "@/lib/theme";

const styles = {
  header:
    "flex h-[calc(3.5rem_+_16px)] shrink-0 items-center justify-between bg-bg px-4 pt-[16px]",
  actions: "flex items-center gap-2",
} as const;

type TopBarProps = {
  mode: ChatMode;
  onChange: (mode: ChatMode) => void;
  unread: Record<ChatMode, boolean>;
  muted?: boolean;
  onToggleMute?: () => void;
};

export function TopBar({
  mode,
  onChange,
  unread,
  muted = false,
  onToggleMute,
}: TopBarProps) {
  function toggleTheme() {
    const current = document.documentElement.dataset.theme;
    const next: ThemeName = current === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch {
      // Persisting is best-effort; the theme still applies this session.
    }
  }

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
        <Avatar onPress={toggleTheme} />
      </div>
    </header>
  );
}
