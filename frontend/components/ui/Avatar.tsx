"use client";

import { BRAND } from "@/lib/brand";
import { UI } from "@/lib/strings";

const styles = {
  button:
    "hit-area relative h-avatar w-avatar cursor-pointer overflow-hidden rounded-pill",
  image: "h-full w-full object-cover",
  fallback:
    "flex h-full w-full items-center justify-center rounded-pill bg-gradient-brand type-btn text-on-primary",
} as const;

type AvatarProps = {
  onPress: () => void;
};

export function Avatar({ onPress }: AvatarProps) {
  return (
    <button
      type="button"
      aria-label={UI.avatarLabel}
      className={styles.button}
      onClick={onPress}
    >
      {BRAND.avatar ? (
        // eslint-disable-next-line @next/next/no-img-element -- brand avatars must render as-is
        <img
          src={BRAND.avatar}
          alt=""
          className={styles.image}
          width={32}
          height={32}
        />
      ) : (
        <span className={styles.fallback}>{UI.avatarInitial}</span>
      )}
    </button>
  );
}
