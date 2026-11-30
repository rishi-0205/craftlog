"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { userMessage } from "@/lib/chat";
import {
  dispatchServerMessage,
  getMicState,
  sendRecordedAudio,
  useModeWatchers,
  useSpokenReplies,
} from "@/lib/conversation-helpers";
import { UI } from "@/lib/strings";
import { confirm, textInput, type AgentKind, type ServerMessage } from "@/lib/types";
import { useAgentSocket } from "@/lib/useAgentSocket";
import { useAudioRecorder } from "@/lib/useAudioRecorder";
import { useSessions } from "@/lib/useSessions";
import { useSpeechSynthesis } from "@/lib/useSpeechSynthesis";
import type { WarmupStatus } from "@/lib/warmup-types";
export function useConversation(warmup: WarmupStatus) {
  const { sessions, dispatch } = useSessions();
  const [activeAgent, setActiveAgentState] = useState<AgentKind>("scribe");
  const [mentorEnabled, setMentorEnabled] = useState(false);
  const [composerOpen, setComposerOpen] = useState(false);
  const activeRef = useRef(activeAgent);
  const sessionsRef = useRef(sessions);
  const pressTargetRef = useRef<{ agent: AgentKind; sessionId: string } | null>(null);
  const spokenIdsRef = useRef<Set<string>>(new Set());
  const speech = useSpeechSynthesis();
  const cancelSpeechRef = useRef(speech.cancel);

  useEffect(() => {
    activeRef.current = activeAgent;
    sessionsRef.current = sessions;
    cancelSpeechRef.current = speech.cancel;
  }, [activeAgent, sessions, speech.cancel]);

  const onScribeMsg = useCallback(
    (msg: ServerMessage) => dispatchServerMessage(dispatch, "scribe", activeRef.current !== "scribe", msg),
    [dispatch],
  );
  const onMentorMsg = useCallback(
    (msg: ServerMessage) => dispatchServerMessage(dispatch, "mentor", activeRef.current !== "mentor", msg),
    [dispatch],
  );
  const onScribeExp = useCallback(() => dispatch({ type: "resetSession", agent: "scribe" }), [dispatch]);
  const onMentorExp = useCallback(() => dispatch({ type: "resetSession", agent: "mentor" }), [dispatch]);

  const scribe = useAgentSocket({
    agent: "scribe", sessionId: sessions.scribe.sessionId, enabled: true,
    onMessage: onScribeMsg, onSessionExpired: onScribeExp,
  });
  const mentor = useAgentSocket({
    agent: "mentor", sessionId: sessions.mentor.sessionId, enabled: mentorEnabled,
    onMessage: onMentorMsg, onSessionExpired: onMentorExp,
  });

  useModeWatchers("scribe", sessions.scribe.sessionId, sessions.scribe.isThinking, scribe.status, warmup, dispatch);
  useModeWatchers("mentor", sessions.mentor.sessionId, sessions.mentor.isThinking, mentor.status, warmup, dispatch);
  useSpokenReplies(sessions[activeAgent].messages, spokenIdsRef, speech.speak);

  const { send: scribeSend } = scribe;
  const { send: mentorSend } = mentor;
  const activeSocket = activeAgent === "scribe" ? scribe : mentor;

  const handleAudioFinish = useCallback((chunks: string[], durationMs: number) => {
    const target = pressTargetRef.current;
    pressTargetRef.current = null;
    const agent = target?.agent ?? activeRef.current;
    const sessionId = target?.sessionId ?? sessionsRef.current[agent].sessionId;
    if (sessionsRef.current[agent].sessionId !== sessionId) return;
    const err = sendRecordedAudio(agent === "scribe" ? scribeSend : mentorSend, sessionId, chunks, durationMs);
    if (err) dispatch({ type: "setError", agent, error: err });
  }, [dispatch, scribeSend, mentorSend]);

  const handleAudioError = useCallback(
    (msg: string) => dispatch({ type: "setError", agent: activeRef.current, error: msg }),
    [dispatch],
  );
  const recorder = useAudioRecorder({ onFinish: handleAudioFinish, onError: handleAudioError });

  const setActiveAgent = useCallback((agent: AgentKind) => {
    for (const msg of sessionsRef.current[agent].messages) spokenIdsRef.current.add(msg.id);
    setActiveAgentState(agent);
    if (agent === "mentor") setMentorEnabled(true);
    dispatch({ type: "markRead", agent });
  }, [dispatch]);

  const pressStart = useCallback(() => {
    const agent = activeRef.current;
    const socketStatus = agent === "scribe" ? scribe.status : mentor.status;
    const current = sessionsRef.current[agent];
    if (socketStatus !== "open" || current.isThinking) return;
    cancelSpeechRef.current();
    pressTargetRef.current = { agent, sessionId: current.sessionId };
    dispatch({ type: "setError", agent, error: null });
    void recorder.start();
  }, [dispatch, mentor.status, recorder, scribe.status]);

  const sendText = useCallback((text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    cancelSpeechRef.current();
    const agent = activeRef.current;
    const current = sessionsRef.current[agent];
    if (current.isThinking) return;
    const send = agent === "scribe" ? scribeSend : mentorSend;
    if (!send(textInput(current.sessionId, trimmed))) return dispatch({ type: "setError", agent, error: UI.notConnected });
    dispatch({ type: "setError", agent, error: null });
    dispatch({ type: "addMessage", agent, message: userMessage(trimmed), hidden: false });
  }, [dispatch, scribeSend, mentorSend]);

  const confirmCard = useCallback((id: string, confirmed: boolean) => {
    const agent = activeRef.current;
    const current = sessionsRef.current[agent];
    const send = agent === "scribe" ? scribeSend : mentorSend;
    dispatch({ type: "setCardStatus", agent, messageId: id, status: confirmed ? "saving" : "redo" });
    if (!send(confirm(current.sessionId, confirmed))) {
      dispatch({ type: "setCardStatus", agent, messageId: id, status: "open" });
      return dispatch({ type: "setError", agent, error: UI.notConnected });
    }
    dispatch({ type: "setError", agent, error: null });
  }, [dispatch, scribeSend, mentorSend]);

  const newSession = useCallback(() => {
    cancelSpeechRef.current();
    recorder.cancel();
    dispatch({ type: "resetSession", agent: activeRef.current });
    setComposerOpen(false);
  }, [dispatch, recorder]);

  const dismissError = useCallback(
    () => dispatch({ type: "setError", agent: activeRef.current, error: null }),
    [dispatch],
  );

  const activeSession = sessions[activeAgent];
  return {
    activeAgent, setActiveAgent, session: activeSession,
    unread: { scribe: sessions.scribe.unread, mentor: sessions.mentor.unread },
    micState: getMicState(recorder.recording, activeSession.isThinking, activeSocket.status),
    pressStart, pressEnd: recorder.stop, composerOpen,
    toggleComposer: () => setComposerOpen((open) => !open),
    sendText, confirmCard, newSession,
    status: activeSocket.status, error: activeSession.error, retry: activeSocket.retry, dismissError,
    muted: speech.muted, setMuted: speech.setMuted,
    isSpeaking: speech.isSpeaking, stopSpeech: speech.cancel,
    unlockSpeech: speech.unlock, unlocked: speech.unlocked, voiceMissing: speech.voiceMissing,
  };
}
