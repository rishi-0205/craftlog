import { createElement } from "react";
import type { HTMLAttributes, ReactNode } from "react";

type CardTag = "div" | "section" | "article" | "a";

type CardProps = {
  as?: CardTag;
  href?: string;
  className?: string;
  children?: ReactNode;
} & Omit<HTMLAttributes<HTMLElement>, "className" | "children">;

const baseClasses =
  "block rounded-card border border-line bg-gradient-surface p-4 shadow-lift";

export function Card({
  as = "div",
  href,
  className = "",
  children,
  ...props
}: CardProps) {
  const interactiveClasses =
    as === "a"
      ? "cursor-pointer focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg focus-visible:outline-none"
      : "";

  return createElement(
    as,
    {
      ...props,
      href: as === "a" ? href : undefined,
      className: `${baseClasses} ${interactiveClasses} ${className}`,
    },
    children,
  );
}
