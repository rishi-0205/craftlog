import type { ButtonHTMLAttributes } from "react";

type ButtonVariant = "primary" | "secondary" | "ghost" | "outline";
type ButtonSize = "sm" | "md" | "lg";

const variantClasses: Record<ButtonVariant, string> = {
  primary: "bg-gradient-brand text-on-primary shadow-lift",
  secondary: "border border-line bg-surface text-fg",
  ghost: "bg-primary text-on-inverse",
  outline: "border-2 border-primary text-fg",
};

const sizeClasses: Record<ButtonSize, string> = {
  ["sm"]: "h-9 px-3",
  ["md"]: "min-h-12 px-4",
  ["lg"]: "min-h-14 px-6",
};

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
};

export function Button({
  variant = "primary",
  size = "md",
  fullWidth = false,
  className = "",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`hit-area type-btn inline-flex cursor-pointer items-center justify-center gap-2 rounded-btn transition-transform duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 ${variantClasses[variant]} ${sizeClasses[size]} ${fullWidth ? "w-full" : ""} ${className}`}
      {...props}
    />
  );
}
