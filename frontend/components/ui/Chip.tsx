import type { ReactNode } from "react";

type ChipTone = "primary" | "neutral" | "success";

const toneClasses: Record<ChipTone, string> = {
  primary: "border border-primary/30 bg-primary/15 text-primary-light",
  neutral: "border border-line bg-surface text-muted",
  success: "border border-success/30 bg-success/15 text-success",
};

type ChipProps = {
  tone?: ChipTone;
  className?: string;
  children: ReactNode;
};

export function Chip({
  tone = "neutral",
  className = "",
  children,
}: ChipProps) {
  return (
    <span
      className={`type-btn inline-flex min-h-8 items-center rounded-pill px-3 ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
