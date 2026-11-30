"use client";

import { UI } from "@/lib/strings";

export type ChatMode = "scribe" | "mentor";

const styles = {
  wrapper: "flex items-center gap-3",
  label:
    "hit-area type-tab inline-flex cursor-pointer items-center gap-1.5 rounded-pill",
  active: "text-fg",
  inactive: "text-muted",
  dot: "h-1.5 w-1.5 shrink-0 rounded-pill bg-primary",
  switch:
    "hit-area relative h-5 w-10 cursor-pointer rounded-pill bg-inverse transition-colors duration-200",
  knob: "absolute left-0.5 top-0.5 h-4 w-4 rounded-pill transition-[transform,background-color] duration-200",
  knobOff: "bg-on-inverse",
  knobOn: "translate-x-5 bg-primary",
} as const;

type ModeSwitchProps = {
  mode: ChatMode;
  onChange: (mode: ChatMode) => void;
  unread: Record<ChatMode, boolean>;
};

export function ModeSwitch({ mode, onChange, unread }: ModeSwitchProps) {
  return (
    <div className={styles.wrapper}>
      <button
        type="button"
        aria-pressed={mode === "scribe"}
        className={`${styles.label} ${mode === "scribe" ? styles.active : styles.inactive}`}
        onClick={() => onChange("scribe")}
      >
        {UI.tabScribe}
        {unread.scribe ? (
          <span aria-hidden="true" className={styles.dot} />
        ) : null}
      </button>

      <button
        type="button"
        role="switch"
        aria-checked={mode === "mentor"}
        aria-label={UI.tabMentor}
        className={styles.switch}
        onClick={() => onChange(mode === "scribe" ? "mentor" : "scribe")}
      >
        <span
          className={`${styles.knob} ${mode === "mentor" ? styles.knobOn : styles.knobOff}`}
        />
      </button>

      <button
        type="button"
        aria-pressed={mode === "mentor"}
        className={`${styles.label} ${mode === "mentor" ? styles.active : styles.inactive}`}
        onClick={() => onChange("mentor")}
      >
        {UI.tabMentor}
        {unread.mentor ? (
          <span aria-hidden="true" className={styles.dot} />
        ) : null}
      </button>
    </div>
  );
}
