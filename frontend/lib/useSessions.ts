"use client";

import { useReducer } from "react";
import type { CardStatus, ChatMessage } from "@/lib/chat";
import { CONFIG } from "@/lib/config";
import { greetings, scribeSeed } from "@/lib/mock-data";
import type { AgentKind } from "@/lib/types";

export type SessionState = {
  sessionId: string;
  messages: ChatMessage[];
  isThinking: boolean;
  unread: boolean;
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
  | {
      type: "setCardStatus";
      agent: AgentKind;
      messageId: string;
      status: CardStatus;
    }
  | { type: "resetSession"; agent: AgentKind }
  | { type: "markRead"; agent: AgentKind };

function createSession(agent: AgentKind, seeded = false): SessionState {
  return {
    sessionId: crypto.randomUUID(),
    messages: seeded
      ? scribeSeed
      : [
          {
            id: crypto.randomUUID(),
            role: "agent",
            text: greetings[agent],
            lang: "hi-IN",
          },
        ],
    isThinking: false,
    unread: false,
  };
}

export function createInitialSessions(): SessionsState {
  return {
    scribe: createSession("scribe", CONFIG.SEED_DEMO),
    mentor: createSession("mentor"),
  };
}

function reducer(state: SessionsState, action: SessionAction): SessionsState {
  const session = state[action.agent];

  switch (action.type) {
    case "addMessage":
      return {
        ...state,
        [action.agent]: {
          ...session,
          messages: [...session.messages, action.message],
          unread: session.unread || action.hidden,
        },
      };
    case "setThinking":
      return {
        ...state,
        [action.agent]: { ...session, isThinking: action.value },
      };
    case "setCardStatus":
      return {
        ...state,
        [action.agent]: {
          ...session,
          messages: session.messages.map((message) =>
            message.id === action.messageId
              ? { ...message, cardStatus: action.status }
              : message,
          ),
        },
      };
    case "resetSession":
      return { ...state, [action.agent]: createSession(action.agent) };
    case "markRead":
      return session.unread
        ? { ...state, [action.agent]: { ...session, unread: false } }
        : state;
  }
}

export function useSessions() {
  const [sessions, dispatch] = useReducer(
    reducer,
    undefined,
    createInitialSessions,
  );

  return { sessions, dispatch };
}
