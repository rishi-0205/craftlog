"use client";

import { useReducer } from "react";
import type { CardStatus, ChatMessage } from "@/lib/chat";
import type { AgentKind } from "@/lib/types";

export type SessionState = {
  sessionId: string;
  messages: ChatMessage[];
  isThinking: boolean;
  unread: boolean;
  error: string | null;
};

export type SessionsState = Record<AgentKind, SessionState>;

export type SessionAction =
  | {
      type: "addMessage";
      agent: AgentKind;
      message: ChatMessage;
      hidden: boolean;
    }
  | { type: "setThinking"; agent: AgentKind; value: boolean }
  | { type: "setError"; agent: AgentKind; error: string | null }
  | { type: "markRead"; agent: AgentKind }
  | {
      type: "setCardStatus";
      agent: AgentKind;
      messageId: string;
      status: CardStatus;
    }
  | { type: "supersedeOpenCards"; agent: AgentKind }
  | { type: "markLatestCardSaved"; agent: AgentKind }
  | { type: "resetSession"; agent: AgentKind };

function createSession(): SessionState {
  return {
    sessionId: crypto.randomUUID(),
    messages: [],
    isThinking: false,
    unread: false,
    error: null,
  };
}

export function createInitialSessions(): SessionsState {
  return {
    scribe: createSession(),
    mentor: createSession(),
  };
}

function updateSession(
  state: SessionsState,
  agent: AgentKind,
  patch: Partial<SessionState>,
): SessionsState {
  return { ...state, [agent]: { ...state[agent], ...patch } };
}

function markLatestSaved(messages: ChatMessage[]): ChatMessage[] | null {
  let targetIndex = -1;
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const status = messages[i].cardStatus;
    if (status === "open" || status === "saving") {
      targetIndex = i;
      break;
    }
  }
  if (targetIndex === -1) return null;
  return messages.map((message, index) =>
    index === targetIndex ? { ...message, cardStatus: "saved" } : message,
  );
}

export function sessionsReducer(
  state: SessionsState,
  action: SessionAction,
): SessionsState {
  const session = state[action.agent];

  switch (action.type) {
    case "addMessage":
      return updateSession(state, action.agent, {
        messages: [...session.messages, action.message],
        unread: session.unread || action.hidden,
      });
    case "setThinking":
      return updateSession(state, action.agent, { isThinking: action.value });
    case "setError":
      return updateSession(state, action.agent, { error: action.error });
    case "markRead":
      return session.unread
        ? updateSession(state, action.agent, { unread: false })
        : state;
    case "setCardStatus":
      return updateSession(state, action.agent, {
        messages: session.messages.map((message) =>
          message.id === action.messageId
            ? { ...message, cardStatus: action.status }
            : message,
        ),
      });
    case "supersedeOpenCards":
      return updateSession(state, action.agent, {
        messages: session.messages.map((message) =>
          message.cardStatus === "open"
            ? { ...message, cardStatus: "redo" }
            : message,
        ),
      });
    case "markLatestCardSaved": {
      const updated = markLatestSaved(session.messages);
      return updated
        ? updateSession(state, action.agent, { messages: updated })
        : state;
    }
    case "resetSession":
      return { ...state, [action.agent]: createSession() };
  }
}

export function useSessions() {
  const [sessions, dispatch] = useReducer(
    sessionsReducer,
    undefined,
    createInitialSessions,
  );

  return { sessions, dispatch };
}
