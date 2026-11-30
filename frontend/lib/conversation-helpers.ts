"use client";

import { useEffect } from "react";
import type { Dispatch, MutableRefObject } from "react";
import type { MicState } from "@/components/dock/MicButton";
import { agentMessage, userMessage } from "@/lib/chat";
import type { ChatMessage } from "@/lib/chat";
import { CONFIG } from "@/lib/config";
import { detectLang, toSpeakable } from "@/lib/speech";
import { UI } from "@/lib/strings";
import { audioChunk, audioEnd } from "@/lib/types";
import type { AgentKind, ServerMessage } from "@/lib/types";
import type { SocketStatus } from "@/lib/useAgentSocket";
import type { SessionAction } from "@/lib/useSessions";
import type { WarmupStatus } from "@/lib/warmup-types";

export function dispatchServerMessage(
  dispatch: Dispatch<SessionAction>,
  agent: AgentKind,
  isHidden: boolean,
  message: ServerMessage,
): void {
  switch (message.type) {
    case "transcript":
      dispatch({ type: "addMessage", agent, message: userMessage(message.payload.text), hidden: false });
      return;
    case "thinking":
      dispatch({ type: "setThinking", agent, value: true });
      return;
    case "agent_text":
      dispatch({ type: "setThinking", agent, value: false });
      dispatch({
        type: "addMessage",
        agent,
        message: agentMessage(message.payload.text, undefined, message.payload.lang),
        hidden: isHidden,
      });
      return;
    case "job_card":
      dispatch({ type: "supersedeOpenCards", agent });
      dispatch({ type: "setThinking", agent, value: false });
      dispatch({ type: "addMessage", agent, message: agentMessage("", message.payload), hidden: isHidden });
      return;
    case "saved":
      dispatch({ type: "markLatestCardSaved", agent });
      return;
    case "error":
      dispatch({ type: "setThinking", agent, value: false });
      dispatch({ type: "setError", agent, error: message.payload.message });
      return;
  }
}

export function sendRecordedAudio(
  send: (raw: string) => boolean,
  sessionId: string,
  chunks: string[],
  durationMs: number,
): string | null {
  if (durationMs < CONFIG.MIN_RECORDING_MS || chunks.length === 0) {
    return UI.tooShort;
  }
  for (const data of chunks) {
    if (!send(audioChunk(sessionId, data))) return UI.notConnected;
  }
  if (!send(audioEnd(sessionId))) return UI.notConnected;
  return null;
}

export function getMicState(
  recording: boolean,
  isThinking: boolean,
  status: SocketStatus,
): MicState {
  if (recording) return "recording";
  if (isThinking) return "processing";
  if (status !== "open") return "disabled";
  return "idle";
}

export function useModeWatchers(
  agent: AgentKind,
  sessionId: string,
  isThinking: boolean,
  status: SocketStatus,
  warmup: WarmupStatus,
  dispatch: Dispatch<SessionAction>,
): void {
  useEffect(() => {
    if (!isThinking) return;
    const limit =
      warmup === "warming"
        ? CONFIG.THINKING_TIMEOUT_COLD_MS
        : CONFIG.THINKING_TIMEOUT_MS;
    const timer = setTimeout(() => {
      dispatch({ type: "setThinking", agent, value: false });
      dispatch({ type: "setError", agent, error: UI.slowServer });
    }, limit);
    return () => clearTimeout(timer);
  }, [agent, isThinking, sessionId, warmup, dispatch]);

  useEffect(() => {
    if (isThinking && (status === "reconnecting" || status === "failed")) {
      dispatch({ type: "setThinking", agent, value: false });
      dispatch({ type: "setError", agent, error: UI.connectionLost });
    }
  }, [agent, isThinking, status, dispatch]);
}

export function useSpokenReplies(
  messages: ChatMessage[],
  spokenIdsRef: MutableRefObject<Set<string>>,
  speak: (text: string, lang?: string) => void,
): void {
  useEffect(() => {
    const last = messages[messages.length - 1];
    if (
      !last ||
      last.role !== "agent" ||
      !last.text.trim() ||
      spokenIdsRef.current.has(last.id)
    ) {
      return;
    }
    spokenIdsRef.current.add(last.id);
    const speakable = toSpeakable(last.text);
    if (speakable) speak(speakable, detectLang(last.text, last.lang));
  }, [messages, spokenIdsRef, speak]);
}
