"use client";

import { useEffect, useState } from "react";
import { Moon, Sun } from "@/components/ui/icons";
import { UI } from "@/lib/strings";
import {
  getInitialTheme,
  THEME_STORAGE_KEY,
  type ThemeName,
} from "@/lib/theme";

const styles = {
  button:
    "hit-area flex h-avatar w-avatar shrink-0 cursor-pointer items-center justify-center rounded-pill bg-inverse text-on-inverse transition-transform duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg active:scale-[0.98]",
  icon: "h-4 w-4",
  sun: "hidden [[data-theme=light]_&]:block ![display:var(--theme-sun-display)]",
  moon: "hidden [[data-theme=dark]_&]:block ![display:var(--theme-moon-display)]",
} as const;

export function ThemeToggle() {
  const [theme, setTheme] = useState<ThemeName>("dark");

  useEffect(() => {
    const current = document.documentElement.dataset.theme;
    setTheme(
      current === "light" || current === "dark" ? current : getInitialTheme(),
    );
  }, []);

  function handleToggle() {
    const next: ThemeName = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    setTheme(next);
    try {
      localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch {
      // Persisting is best-effort; the theme still applies this session.
    }
  }

  const label = theme === "dark" ? UI.themeToLight : UI.themeToDark;

  return (
    <button
      type="button"
      aria-label={label}
      className={styles.button}
      onClick={handleToggle}
    >
      <Sun className={`${styles.icon} ${styles.sun}`} />
      <Moon className={`${styles.icon} ${styles.moon}`} />
    </button>
  );
}
