import type { Config } from "tailwindcss";
import plugin from "tailwindcss/plugin";

const fontFamilies = {
  sans: [
    "var(--font-fustat)",
    "var(--font-deva-sans)",
    "system-ui",
    "sans-serif",
  ],
  serif: ["var(--font-ibarra)", "var(--font-deva-serif)", "Georgia", "serif"],
  mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
};

type TypeStyle = [
  family: "sans" | "serif",
  size: number,
  weight: number,
  tracking: string,
  leading: number | "auto",
  transform?: "italic" | "uppercase",
];

const typeStyles: Record<string, TypeStyle> = {
  tab: ["serif", 16, 600, "-0.075em", "auto"],
  chat: ["sans", 12, 400, "-0.025em", "auto"],
  "card-title": ["serif", 20, 400, "-0.075em", "auto", "italic"],
  "vehicle-no": ["sans", 16, 700, "-0.05em", 16],
  "vehicle-name": ["sans", 12, 700, "-0.05em", 12],
  "vehicle-brand": ["serif", 8, 400, "-0.05em", 8, "italic"],
  "problems-label": ["sans", 8, 300, "0.1em", 12, "uppercase"],
  problem: ["sans", 8, 600, "-0.025em", 8],
  btn: ["sans", 12, 500, "-0.05em", 12],
  input: ["sans", 16, 400, "0", "auto"],
  "modal-title": ["serif", 22, 600, "-0.03em", 28],
  "modal-body": ["sans", 14, 400, "-0.01em", 21],
};

const typePlugin = plugin(({ addComponents }) => {
  const components: Record<string, Record<string, string | string[]>> = {};

  for (const [name, style] of Object.entries(typeStyles)) {
    const [family, size, weight, tracking, leading, transform] = style;
    const lineHeight =
      leading === "auto" ? "normal" : `calc(${leading}px * var(--type-scale))`;

    components[`.type-${name}`] = {
      fontFamily: fontFamilies[family].join(", "),
      fontSize: `calc(${size}px * var(--type-scale))`,
      fontWeight: String(weight),
      letterSpacing: tracking,
      lineHeight,
      ...(transform === "italic" ? { fontStyle: "italic" } : {}),
      ...(transform === "uppercase" ? { textTransform: "uppercase" } : {}),
    };
  }

  addComponents(components);
});

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: "rgb(var(--color-bg) / <alpha-value>)",
        "bg-deep": "rgb(var(--color-bg-deep) / <alpha-value>)",
        surface: "rgb(var(--color-surface) / <alpha-value>)",
        line: "rgb(var(--color-line) / <alpha-value>)",
        fg: "rgb(var(--color-fg) / <alpha-value>)",
        muted: "rgb(var(--color-muted) / <alpha-value>)",
        inverse: "rgb(var(--color-inverse) / <alpha-value>)",
        "on-inverse": "rgb(var(--color-on-inverse) / <alpha-value>)",
        primary: "rgb(var(--color-primary) / <alpha-value>)",
        "primary-light": "rgb(var(--color-primary-light) / <alpha-value>)",
        "primary-deep": "rgb(var(--color-primary-deep) / <alpha-value>)",
        "on-primary": "rgb(var(--color-on-primary) / <alpha-value>)",
        success: "rgb(var(--color-success) / <alpha-value>)",
        stage: "rgb(var(--color-stage) / <alpha-value>)",
        scrim: "rgb(var(--color-scrim) / <alpha-value>)",
      },
      backgroundImage: {
        "gradient-brand": "var(--gradient-brand)",
        "gradient-glow": "var(--gradient-glow)",
        "gradient-canvas": "var(--gradient-canvas)",
        "gradient-surface": "var(--gradient-surface)",
        "fade-top": "var(--gradient-fade-top)",
        "fade-bottom": "var(--gradient-fade-bottom)",
      },
      fontFamily: fontFamilies,
      spacing: {
        mic: "84px",
        ring: "100px",
        tile: "40px",
        avatar: "32px",
        "phone-w": "390px",
        "phone-h": "844px",
        "card-w": "calc(240px * var(--type-scale))",
      },
      fontSize: {
        display: ["2.5rem", { lineHeight: "1.1" }],
        title: ["1.75rem", { lineHeight: "1.2" }],
        body: ["1.125rem", { lineHeight: "1.5" }],
        caption: ["1rem", { lineHeight: "1.4" }],
      },
      keyframes: {
        "pulse-ring": {
          "0%": { boxShadow: "0 0 0 0 rgb(var(--color-primary) / 0.5)" },
          "100%": { boxShadow: "0 0 0 16px rgb(var(--color-primary) / 0)" },
        },
        "dot-bounce": {
          "0%, 80%, 100%": { transform: "translateY(0)" },
          "40%": { transform: "translateY(-0.375rem)" },
        },
        wave: {
          "0%": { transform: "scaleY(0.35)" },
          "100%": { transform: "scaleY(1)" },
        },
      },
      animation: {
        "pulse-ring": "pulse-ring 1.5s ease-out infinite",
        "dot-bounce": "dot-bounce 1.2s ease-in-out infinite",
        wave: "wave 0.9s ease-in-out infinite alternate",
      },
      borderRadius: {
        bubble: "6px",
        card: "6px",
        mic: "24px",
        "mic-circle": "42px",
        "mic-ring": "32px",
        "mic-ring-circle": "50px",
        tile: "8px",
        btn: "4px",
        pill: "9999px",
      },
      boxShadow: {
        lift: "0 10px 30px -12px rgb(0 0 0 / 0.45)",
      },
    },
  },
  plugins: [typePlugin],
};

export default config;
