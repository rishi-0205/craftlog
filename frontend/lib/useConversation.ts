"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { MicState } from "@/components/dock/MicButton";
import { agentMessage, countAgentTurns, userMessage } from "@/lib/chat";
import type { ChatMessage } from "@/lib/chat";
import { cannedUserLine } from "@/lib/mock-data";
import { getMockReply } from "@/lib/mock-responder";
import { AGENTS, clearTimer, clearTimers, createTimers } from "@/lib/session";
import { UI } from "@/lib/strings";
import { useSessions } from "@/lib/useSessions";
import type { AgentKind } from "@/lib/types";

export function useConversation() {
  const { sessions, dispatch } = useSessions();
  const [activeAgent, setActiveAgentState] = useState<AgentKind>("scribe");
  const [micState, setMicState] = useState<MicState>("idle");
  const [composerOpen, setComposerOpen] = useState(false);
  const sessionsRef = useRef(sessions);
  const activeRef = useRef(activeAgent);
  const recordingRef = useRef(false);
  const timers = useRef(createTimers());

  useEffect(() => {
    sessionsRef.current = sessions;
    activeRef.current = activeAgent;
  }, [sessions, activeAgent]);

  useEffect(() => {
    const activeTimers = timers.current;
    return () => {
      for (const agent of AGENTS) clearTimers(activeTimers, agent);
    };
  }, []);

  const addMessage = useCallback(
    (agent: AgentKind, message: ChatMessage, hidden: boolean) => {
      dispatch({ type: "addMessage", agent, message, hidden });
    },
    [dispatch],
  );

  const appendReply = useCallback(
    (agent: AgentKind, sessionId: string, turn: number) => {
      if (sessionsRef.current[agent].sessionId !== sessionId) return;
      for (const message of getMockReply(agent, turn)) {
        addMessage(agent, message, activeRef.current !== agent);
      }
      dispatch({ type: "setThinking", agent, value: false });
    },
    [addMessage, dispatch],
  );

  const setActiveAgent = useCallback(
    (agent: AgentKind) => {
      setActiveAgentState(agent);
      dispatch({ type: "markRead", agent });
      setMicState("idle");
      recordingRef.current = false;
    },
    [dispatch],
  );

  const pressStart = useCallback(() => {
    if (micState !== "idle") return;
    recordingRef.current = true;
    setMicState("recording");
  }, [micState]);

  const pressEnd = useCallback(() => {
    if (!recordingRef.current) return;
    recordingRef.current = false;
    const agent = activeRef.current;
    const session = sessionsRef.current[agent];
    const sessionId = session.sessionId;
    const turn = countAgentTurns(session.messages);
    setMicState("processing");
    clearTimer(timers.current, agent, "mic");
    timers.current[agent].mic = setTimeout(() => {
      timers.current[agent].mic = null;
      if (sessionsRef.current[agent].sessionId !== sessionId) return;
      addMessage(agent, userMessage(cannedUserLine[agent]), false);
      appendReply(agent, sessionId, turn);
      setMicState((current) => (current === "processing" ? "idle" : current));
    }, 1200);
  }, [addMessage, appendReply]);

  const sendText = useCallback(
    (text: string) => {
      const trimmed = text.trim();
      if (!trimmed) return;
      const agent = activeRef.current;
      const session = sessionsRef.current[agent];
      if (session.isThinking) return;
      const sessionId = session.sessionId;
      const turn = countAgentTurns(session.messages);
      addMessage(agent, userMessage(trimmed), false);
      dispatch({ type: "setThinking", agent, value: true });
      clearTimer(timers.current, agent, "reply");
      timers.current[agent].reply = setTimeout(() => {
        timers.current[agent].reply = null;
        appendReply(agent, sessionId, turn);
      }, 900);
    },
    [addMessage, appendReply, dispatch],
  );

  const confirmCard = useCallback(
    (id: string, confirmed: boolean) => {
      const agent = activeRef.current;
      dispatch({
        type: "setCardStatus",
        agent,
        messageId: id,
        status: confirmed ? "saved" : "redo",
      });
      if (confirmed) return;
      addMessage(agent, agentMessage(UI.fixPrompt), false);
    },
    [addMessage, dispatch],
  );

  const newSession = useCallback(() => {
    const agent = activeRef.current;
    clearTimers(timers.current, agent);
    recordingRef.current = false;
    dispatch({ type: "resetSession", agent });
    setMicState("idle");
    setComposerOpen(false);
  }, [dispatch]);

  return {
    activeAgent,
    setActiveAgent,
    session: sessions[activeAgent],
    unread: { scribe: sessions.scribe.unread, mentor: sessions.mentor.unread },
    micState,
    pressStart,
    pressEnd,
    composerOpen,
    toggleComposer: () => setComposerOpen((open) => !open),
    sendText,
    confirmCard,
    newSession,
  };
}
