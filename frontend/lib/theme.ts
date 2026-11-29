export const THEMES = ["dark", "light"] as const;

export type ThemeName = (typeof THEMES)[number];

export const THEME_STORAGE_KEY = "craftlog-theme";

export const DEFAULT_THEME: ThemeName = "light";

export function getInitialTheme(): ThemeName {
  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === "dark" || stored === "light") {
      return stored;
    }
  } catch {
    // Storage can be blocked; the default theme still applies.
  }

  return DEFAULT_THEME;
}
