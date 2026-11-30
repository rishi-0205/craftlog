"use client";

import type { ComponentType } from "react";

const styles = {
  button:
    "hit-area flex h-tile w-tile items-center justify-center rounded-tile transition-colors duration-150 motion-reduce:transition-none",
  active: "cursor-pointer bg-primary text-on-primary",
  inactive: "cursor-pointer bg-inverse text-on-inverse",
  disabled: "cursor-not-allowed border border-line bg-surface text-muted",
  icon: "h-5 w-5",
} as const;

const stateClasses = {
  disabled: styles.disabled,
  active: styles.active,
  inactive: styles.inactive,
} as const;

function resolveState(disabled: boolean, active: boolean) {
  if (disabled) return "disabled";
  if (active) return "active";
  return "inactive";
}

type DockTileProps = {
  icon: ComponentType<{ className?: string }>;
  label: string;
  onPress: () => void;
  active: boolean;
  disabled?: boolean;
};

export function DockTile({
  icon: Icon,
  label,
  onPress,
  active,
  disabled = false,
}: DockTileProps) {
  const look = stateClasses[resolveState(disabled, active)];

  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active}
      disabled={disabled}
      className={`${styles.button} ${look}`}
      onClick={disabled ? undefined : onPress}
    >
      <Icon className={styles.icon} />
    </button>
  );
}
