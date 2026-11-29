"use client";

import type { ComponentType } from "react";

const styles = {
  button:
    "hit-area flex h-tile w-tile cursor-pointer items-center justify-center rounded-tile transition-colors duration-150",
  active: "bg-primary text-on-primary",
  inactive: "bg-inverse text-on-inverse",
  icon: "h-5 w-5",
} as const;

type DockTileProps = {
  icon: ComponentType<{ className?: string }>;
  label: string;
  onPress: () => void;
  active: boolean;
};

export function DockTile({
  icon: Icon,
  label,
  onPress,
  active,
}: DockTileProps) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active}
      className={`${styles.button} ${active ? styles.active : styles.inactive}`}
      onClick={onPress}
    >
      <Icon className={styles.icon} />
    </button>
  );
}
