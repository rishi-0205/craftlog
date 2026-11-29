import type { MutableRefObject } from "react";
import { CONFIG } from "@/lib/config";
import { parseServerMessage } from "@/lib/types";
import type { ServerMessage } from "@/lib/types";

const MAX_BACKOFF_MS = 30000;

export type SocketStatus =
  | "idle"
  | "connecting"
  | "open"
  | "reconnecting"
  | "failed";

export function buildSocketUrl(sessionId: string): string {
  let base: string = CONFIG.WS_URL;
  if (
    typeof window !== "undefined" &&
    window.location.protocol === "https:" &&
    base.startsWith("ws://")
  ) {
    base = `wss://${base.slice("ws://".length)}`;
  }
  return `${base.replace(/\/+$/, "")}/ws/${sessionId}`;
}

export function getReconnectDelay(attempt: number): number {
  return Math.min(CONFIG.RECONNECT_BASE_DELAY_MS * 2 ** attempt, MAX_BACKOFF_MS);
}

export function isSessionExpired(disconnectedAt: number | null): boolean {
  return (
    disconnectedAt !== null &&
    Date.now() - disconnectedAt > CONFIG.SESSION_GRACE_MS
  );
}

export function clearTimerRef(
  timerRef: MutableRefObject<ReturnType<typeof setTimeout> | null>,
): void {
  if (timerRef.current) {
    clearTimeout(timerRef.current);
    timerRef.current = null;
  }
}

export function detachAndCloseSocket(socket: WebSocket | null): void {
  if (!socket) return;
  socket.onopen = null;
  socket.onmessage = null;
  socket.onerror = null;
  socket.onclose = null;
  if (
    socket.readyState === WebSocket.OPEN ||
    socket.readyState === WebSocket.CONNECTING
  ) {
    socket.close(1000);
  }
}

export function resetSocketState(
  timerRef: MutableRefObject<ReturnType<typeof setTimeout> | null>,
  socketRef: MutableRefObject<WebSocket | null>,
  disconnectedAtRef: MutableRefObject<number | null>,
  attemptsRef: MutableRefObject<number>,
): void {
  clearTimerRef(timerRef);
  detachAndCloseSocket(socketRef.current);
  socketRef.current = null;
  disconnectedAtRef.current = null;
  attemptsRef.current = 0;
}

type BindHandlers = {
  isActive: (ws: WebSocket) => boolean;
  onOpen: (ws: WebSocket) => void;
  onMessage: (message: ServerMessage) => void;
  onClose: () => void;
};

export function createManagedSocket(
  url: string,
  handlers: BindHandlers,
): WebSocket | null {
  let ws: WebSocket;
  try {
    ws = new WebSocket(url);
  } catch {
    return null;
  }
  ws.onopen = () => handlers.isActive(ws) && handlers.onOpen(ws);
  ws.onmessage = (event) => {
    if (!handlers.isActive(ws) || typeof event.data !== "string") return;
    const parsed = parseServerMessage(event.data);
    if (parsed) handlers.onMessage(parsed);
  };
  ws.onerror = () => {};
  ws.onclose = () => handlers.isActive(ws) && handlers.onClose();
  return ws;
}

export function bindWakeListeners(onWake: () => void): () => void {
  const onVisible = () => {
    if (document.visibilityState === "visible") onWake();
  };
  window.addEventListener("online", onWake);
  document.addEventListener("visibilitychange", onVisible);
  return () => {
    window.removeEventListener("online", onWake);
    document.removeEventListener("visibilitychange", onVisible);
  };
}
