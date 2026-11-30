"use client";

import { Spinner, Waveform } from "@/components/ui/icons";
import { UI } from "@/lib/strings";

export type MicState = "idle" | "recording" | "processing" | "disabled";

const styles = {
  wrapper: "relative grid h-ring w-ring place-items-center",
  ring: "pointer-events-none absolute inset-0 border-[1.5px] border-dotted border-inverse transition-[border-radius] duration-300 ease-in-out",
  button:
    "flex h-mic w-mic cursor-pointer select-none items-center justify-center transition-[border-radius,transform] duration-300 ease-in-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg disabled:cursor-not-allowed",
  waveform: "h-7 w-8",
  spinner: "h-10 w-10",
} as const;

const stateClasses: Record<MicState, string> = {
  idle: "bg-gradient-brand text-on-primary shadow-lift active:scale-[0.98]",
  recording:
    "animate-pulse-ring scale-105 bg-gradient-brand text-on-primary shadow-lift",
  processing: "bg-gradient-brand text-on-primary shadow-lift",
  disabled: "bg-surface text-muted",
};

type MicButtonProps = {
  state: MicState;
  onPressStart: () => void;
  onPressEnd: () => void;
};

export function MicButton({ state, onPressStart, onPressEnd }: MicButtonProps) {
  const inactive = state === "disabled" || state === "processing";
  const shape = state === "recording" ? "rounded-mic" : "rounded-mic-circle";

  function handleClick() {
    if (state === "recording") onPressEnd();
    else onPressStart();
  }

  return (
    <div className={styles.wrapper}>
      <span
        aria-hidden="true"
        className={`${styles.ring} ${
          state === "recording" ? "rounded-mic-ring" : "rounded-mic-ring-circle"
        }`}
      />
      <button
        type="button"
        aria-label={state === "recording" ? UI.pause : UI.mic}
        aria-pressed={state === "recording"}
        disabled={inactive}
        className={`${styles.button} ${shape} ${stateClasses[state]}`}
        onClick={handleClick}
        onContextMenu={(event) => event.preventDefault()}
      >
        {state === "processing" ? (
          <Spinner className={styles.spinner} />
        ) : (
          <Waveform
            className={styles.waveform}
            animated={state === "recording"}
          />
        )}
      </button>
    </div>
  );
}
