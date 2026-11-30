"use client";

import { DockTile } from "@/components/dock/DockTile";
import { MicButton } from "@/components/dock/MicButton";
import type { MicState } from "@/components/dock/MicButton";
import { Keyboard, Pause, Stop } from "@/components/ui/icons";
import { UI } from "@/lib/strings";

const styles = {
  dock: "flex shrink-0 items-center justify-between bg-bg px-[30px] pt-4 pb-[max(1.5rem,env(safe-area-inset-bottom))]",
} as const;

type DockProps = {
  state: MicState;
  onPressStart: () => void;
  onPressEnd: () => void;
  onKeyboard: () => void;
  isSpeaking: boolean;
  onStopSpeech: () => void;
  keyboardActive?: boolean;
};

export function Dock({
  state,
  onPressStart,
  onPressEnd,
  onKeyboard,
  isSpeaking,
  onStopSpeech,
  keyboardActive = false,
}: DockProps) {
  return (
    <div className={styles.dock}>
      <DockTile
        icon={Keyboard}
        label={UI.keyboard}
        onPress={onKeyboard}
        active={keyboardActive}
      />
      <MicButton
        state={state}
        onPressStart={onPressStart}
        onPressEnd={onPressEnd}
      />
      {state === "recording" ? (
        <DockTile
          icon={Pause}
          label={UI.pause}
          onPress={onPressEnd}
          active={false}
        />
      ) : (
        <DockTile
          icon={Stop}
          label={UI.stopSpeech}
          onPress={onStopSpeech}
          active={false}
          disabled={!isSpeaking}
        />
      )}
    </div>
  );
}
