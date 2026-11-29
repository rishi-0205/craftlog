"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CONFIG } from "@/lib/config";
import {
  bindWakeListeners, buildSocketUrl, clearTimerRef, createManagedSocket,
  detachAndCloseSocket, getReconnectDelay, isSessionExpired, resetSocketState,
} from "@/lib/socket-utils";
import type { SocketStatus } from "@/lib/socket-utils";
import { agentSelect } from "@/lib/types";
import type { AgentKind, ServerMessage } from "@/lib/types";

export type { SocketStatus };

type UseAgentSocketOptions = {
  agent: AgentKind;
  sessionId: string;
  enabled: boolean;
  onMessage: (message: ServerMessage) => void;
  onSessionExpired: () => void;
};

export function useAgentSocket({
  agent, sessionId, enabled, onMessage, onSessionExpired,
}: UseAgentSocketOptions) {
  const [status, setStatusState] = useState<SocketStatus>(() => (enabled ? "connecting" : "idle"));
  const statusRef = useRef<SocketStatus>(status);
  const socketRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const agentSentRef = useRef<string | null>(null);
  const disconnectedAtRef = useRef<number | null>(null);
  const attemptsRef = useRef(0);
  const mountedRef = useRef(false);
  const connectRef = useRef<(asReconnect: boolean) => void>(() => {});
  const onMessageRef = useRef(onMessage);
  const onExpiredRef = useRef(onSessionExpired);

  useEffect(() => {
    onMessageRef.current = onMessage;
    onExpiredRef.current = onSessionExpired;
  }, [onMessage, onSessionExpired]);

  const setStatus = useCallback((next: SocketStatus) => {
    statusRef.current = next;
    setStatusState(next);
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    resetSocketState(timerRef, socketRef, disconnectedAtRef, attemptsRef);
    if (!enabled) {
      setStatus("idle");
      return () => {
        mountedRef.current = false;
      };
    }

    let disposed = false;

    function scheduleReconnect() {
      if (disposed) return;
      if (disconnectedAtRef.current === null) disconnectedAtRef.current = Date.now();
      if (attemptsRef.current >= CONFIG.RECONNECT_MAX_ATTEMPTS) return setStatus("failed");
      const delay = getReconnectDelay(attemptsRef.current);
      attemptsRef.current += 1;
      setStatus("reconnecting");
      clearTimerRef(timerRef);
      timerRef.current = setTimeout(() => {
        timerRef.current = null;
        if (!disposed) openSocket(true);
      }, delay);
    }

    function openSocket(asReconnect: boolean) {
      if (disposed) return;
      clearTimerRef(timerRef);
      detachAndCloseSocket(socketRef.current);
      socketRef.current = null;
      setStatus(asReconnect ? "reconnecting" : "connecting");

      const ws = createManagedSocket(buildSocketUrl(sessionId), {
        isActive: (candidate) => !disposed && socketRef.current === candidate,
        onOpen: (activeWs) => {
          if (isSessionExpired(disconnectedAtRef.current)) {
            disconnectedAtRef.current = null;
            detachAndCloseSocket(activeWs);
            socketRef.current = null;
            return onExpiredRef.current();
          }
          disconnectedAtRef.current = null;
          attemptsRef.current = 0;
          if (agentSentRef.current !== sessionId) {
            activeWs.send(agentSelect(sessionId, agent));
            agentSentRef.current = sessionId;
          }
          setStatus("open");
        },
        onMessage: (parsed) => onMessageRef.current(parsed),
        onClose: () => {
          socketRef.current = null;
          scheduleReconnect();
        },
      });
      if (!ws) return scheduleReconnect();
      socketRef.current = ws;
    }

    connectRef.current = openSocket;
    openSocket(false);
    const unbindWake = bindWakeListeners(() => {
      if (!disposed && (statusRef.current === "failed" || statusRef.current === "reconnecting")) {
        attemptsRef.current = 0;
        openSocket(true);
      }
    });

    return () => {
      disposed = true;
      mountedRef.current = false;
      connectRef.current = () => {};
      unbindWake();
      resetSocketState(timerRef, socketRef, disconnectedAtRef, attemptsRef);
    };
  }, [agent, sessionId, enabled, setStatus]);

  const send = useCallback((raw: string): boolean => {
    const ws = socketRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return false;
    ws.send(raw);
    return true;
  }, []);

  const retry = useCallback(() => {
    if (!enabled || !mountedRef.current) return;
    if (isSessionExpired(disconnectedAtRef.current)) {
      disconnectedAtRef.current = null;
      attemptsRef.current = 0;
      return onExpiredRef.current();
    }
    attemptsRef.current = 0;
    connectRef.current(true);
  }, [enabled]);

  return { status, send, retry };
}
