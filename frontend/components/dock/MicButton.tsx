"use client";

import type { PointerEvent } from "react";
import { Spinner, Waveform } from "@/components/ui/icons";
import { UI } from "@/lib/strings";

export type MicState = "idle" | "recording" | "processing" | "disabled";

const styles = {
  wrapper: "relative grid h-ring w-ring place-items-center",
  ring: "pointer-events-none absolute inset-0 rounded-full border-[1.5px] border-dotted border-inverse",
  button:
    "flex h-mic w-mic cursor-pointer touch-none select-none items-center justify-center rounded-full transition-transform duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg disabled:cursor-not-allowed",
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

  function handlePointerDown(event: PointerEvent<HTMLButtonElement>) {
    if (inactive) {
      return;
    }
    event.currentTarget.setPointerCapture(event.pointerId);
    onPressStart();
  }

  function releasePointer(event: PointerEvent<HTMLButtonElement>) {
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
    onPressEnd();
  }

  return (
    <div className={styles.wrapper}>
      <span aria-hidden="true" className={styles.ring} />
      <button
        type="button"
        aria-label={state === "recording" ? UI.recording : UI.mic}
        aria-pressed={state === "recording"}
        disabled={inactive}
        className={`${styles.button} ${stateClasses[state]}`}
        onPointerDown={handlePointerDown}
        onPointerUp={releasePointer}
        onPointerCancel={releasePointer}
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
