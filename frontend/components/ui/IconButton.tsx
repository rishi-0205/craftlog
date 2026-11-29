import type { ButtonHTMLAttributes } from "react";

type IconButtonVariant = "ghost" | "secondary";

const variantClasses: Record<IconButtonVariant, string> = {
  ghost: "bg-transparent text-fg",
  secondary: "border border-line bg-surface text-fg",
};

type IconButtonProps = Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  "aria-label"
> & {
  "aria-label": string;
  variant?: IconButtonVariant;
};

export function IconButton({
  variant = "ghost",
  className = "",
  type = "button",
  ...props
}: IconButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex h-12 w-12 shrink-0 cursor-pointer items-center justify-center rounded-pill transition-transform duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 ${variantClasses[variant]} ${className}`}
      {...props}
    />
  );
}
