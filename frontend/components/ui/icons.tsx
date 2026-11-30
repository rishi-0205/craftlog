const styles = {
  icon: "h-5 w-5",
  spinner: "animate-spin",
  waveBar: "animate-wave origin-center",
} as const;

const baseProps = {
  "aria-hidden": true,
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.75,
  strokeLinecap: "round",
  strokeLinejoin: "round",
} as const;

const waveformBars = [10, 18, 26, 14, 28, 20, 12];

type IconProps = {
  className?: string;
};

type WaveformProps = IconProps & {
  animated?: boolean;
};

export function Keyboard({ className = styles.icon }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} {...baseProps}>
      <rect x="2.5" y="6" width="19" height="12" rx="2" />
      <path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M6 14h.01M18 14h.01M9 14h6" />
    </svg>
  );
}

export function Close({ className = styles.icon }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} {...baseProps}>
      <path d="M6 6l12 12M18 6 6 18" />
    </svg>
  );
}

export function Pause({ className = styles.icon }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      aria-hidden="true"
      fill="currentColor"
    >
      <rect x="7" y="6" width="3.5" height="12" rx="1" />
      <rect x="13.5" y="6" width="3.5" height="12" rx="1" />
    </svg>
  );
}

export function Camera({ className = styles.icon }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} {...baseProps}>
      <path d="M4 8h3l2-2h6l2 2h3v10H4z" />
      <circle cx="12" cy="13" r="3" />
    </svg>
  );
}

export function Waveform({
  className = styles.icon,
  animated = false,
}: WaveformProps) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 32 28"
      className={className}
      fill="currentColor"
    >
      {waveformBars.map((height, index) => (
        <rect
          key={`${height}-${index}`}
          x={index * 5}
          y={(28 - height) / 2}
          width="2"
          height={height}
          rx="1"
          className={animated ? styles.waveBar : undefined}
          style={animated ? { animationDelay: `${index * 90}ms` } : undefined}
        />
      ))}
    </svg>
  );
}

export function Spinner({ className = styles.icon }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={`${styles.spinner} ${className}`}
      {...baseProps}
    >
      <circle cx="12" cy="12" r="9" opacity="0.25" />
      <path d="M21 12a9 9 0 0 0-9-9" />
    </svg>
  );
}

export function Speaker({ className = styles.icon }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} {...baseProps}>
      <path d="M11 5 6 9H3v6h3l5 4z" />
      <path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" />
    </svg>
  );
}

export function SpeakerOff({ className = styles.icon }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} {...baseProps}>
      <path d="M11 5 6 9H3v6h3l5 4z" />
      <path d="m21 9-6 6M15 9l6 6" />
    </svg>
  );
}
