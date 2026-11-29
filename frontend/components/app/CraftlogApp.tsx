"use client";

import { ChatView } from "@/components/app/ChatView";
import { Dock } from "@/components/dock/Dock";
import { TextComposer } from "@/components/dock/TextComposer";
import { TopBar } from "@/components/shell/TopBar";
import { UI } from "@/lib/strings";
import { useConversation } from "@/lib/useConversation";

const styles = {
  app: "flex h-full w-full flex-col overflow-hidden bg-bg",
  caption: "type-btn shrink-0 pb-1 text-center text-muted",
} as const;

export function CraftlogApp() {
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
  } = useConversation();

  return (
    <div className={styles.app}>
      <TopBar mode={activeAgent} onChange={setActiveAgent} unread={unread} />
      <ChatView
        messages={session.messages}
        isThinking={session.isThinking}
        onConfirm={confirmCard}
      />
      {composerOpen ? (
        <TextComposer
          onSend={sendText}
          disabled={session.isThinking || micState === "processing"}
        />
      ) : null}
      {micState === "recording" ? (
        <p className={styles.caption}>{UI.recording}</p>
      ) : null}
      <Dock
        state={micState}
        onPressStart={pressStart}
        onPressEnd={pressEnd}
        onKeyboard={toggleComposer}
        onNewSession={newSession}
        keyboardActive={composerOpen}
      />
    </div>
  );
}
