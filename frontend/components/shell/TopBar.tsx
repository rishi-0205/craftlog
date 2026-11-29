"use client";

import { Avatar } from "@/components/ui/Avatar";
import { ModeSwitch } from "@/components/shell/ModeSwitch";
import type { ChatMode } from "@/components/shell/ModeSwitch";
import { THEME_STORAGE_KEY } from "@/lib/theme";
import type { ThemeName } from "@/lib/theme";

const styles = {
  header:
    "flex h-[calc(3.5rem_+_16px)] shrink-0 items-center justify-between bg-bg px-4 pt-[16px]",
} as const;

type TopBarProps = {
  mode: ChatMode;
  onChange: (mode: ChatMode) => void;
  unread: Record<ChatMode, boolean>;
};

export function TopBar({ mode, onChange, unread }: TopBarProps) {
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
      <Avatar onPress={toggleTheme} />
    </header>
  );
}
