"use client";

import { ChatView } from "@/components/app/ChatView";
import { StatusBar } from "@/components/app/StatusBar";
import { WakeupModal } from "@/components/app/WakeupModal";
import { Dock } from "@/components/dock/Dock";
import { TextComposer } from "@/components/dock/TextComposer";
import { TopBar } from "@/components/shell/TopBar";
import { UI } from "@/lib/strings";
import { useConversation } from "@/lib/useConversation";
import { useWarmupContext } from "@/lib/WarmupContext";

const styles = {
  app: "flex h-full w-full flex-col overflow-hidden bg-bg",
  content: "relative flex min-h-0 flex-1 flex-col overflow-hidden",
  caption: "type-btn shrink-0 pb-1 text-center text-muted",
} as const;

export function CraftlogApp() {
  const warmup = useWarmupContext();
  const {
    activeAgent,
    setActiveAgent,
    session,
    unread,
    micState,
    pressStart,
    pressEnd,
    composerOpen,
    toggleComposer,
    sendText,
    confirmCard,
    newSession,
    status,
    error,
    retry,
    muted,
    setMuted,
    isSpeaking,
    stopSpeech,
    unlockSpeech,
    unlocked,
    voiceMissing,
  } = useConversation(warmup.status);

  function handleFirstPointerDown() {
    if (!unlocked) unlockSpeech();
  }

  return (
    <div
      className={styles.app}
      onPointerDownCapture={handleFirstPointerDown}
    >
      <TopBar
        mode={activeAgent}
        onChange={setActiveAgent}
        unread={unread}
        muted={muted}
        onToggleMute={() => setMuted(!muted)}
        onNewSessionPress={newSession}
        newSessionDisabled={micState === "recording"}
      />
      <div className={styles.content}>
        <ChatView
          messages={session.messages}
          isThinking={session.isThinking}
          onConfirm={confirmCard}
        />
        <StatusBar
          status={status}
          error={error}
          onRetry={retry}
          voiceMissing={unlocked && voiceMissing}
          warmup={warmup.status}
          warmupElapsedMs={warmup.elapsedMs}
          isThinking={session.isThinking}
          onWarmupRetry={warmup.start}
        />
        {composerOpen ? (
          <TextComposer
            onSend={sendText}
            disabled={status !== "open" || session.isThinking}
          />
        ) : null}
        {micState === "recording" ? (
          <p className={styles.caption}>{UI.recording}</p>
        ) : null}
        <WakeupModal
          open={warmup.modalOpen}
          onDismiss={warmup.dismissModal}
        />
      </div>
      <Dock
        state={micState}
        onPressStart={pressStart}
        onPressEnd={pressEnd}
        onKeyboard={toggleComposer}
        isSpeaking={isSpeaking}
        onStopSpeech={stopSpeech}
        keyboardActive={composerOpen}
      />
    </div>
  );
}
