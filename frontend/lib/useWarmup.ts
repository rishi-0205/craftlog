"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { CONFIG } from "@/lib/config";
import { clearTimerRef } from "@/lib/socket-utils";
import { fetchWarmup } from "@/lib/warmup-client";
import type { WarmupResponse, WarmupStatus } from "@/lib/warmup-types";

export function useWarmup() {
  const [status, setStatus] = useState<WarmupStatus>("idle");
  const [elapsedMs, setElapsedMs] = useState<number | null>(null);
  const statusRef = useRef<WarmupStatus>("idle");
  const startedRef = useRef(false);
  const disposedRef = useRef(false);
  const pollingRef = useRef(false);
  const readyAtRef = useRef<number | null>(null);
  const warmingSinceRef = useRef<number | null>(null);
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const deadlineTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const disposeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const requestRef = useRef<AbortController | null>(null);
  const pollRef = useRef<() => void>(() => {});
  const setCurrent = useCallback(
    (next: WarmupStatus, elapsed: number | null) => {
      statusRef.current = next;
      setStatus(next);
      setElapsedMs(elapsed);
    },
    [],
  );

  const stopPolling = useCallback(() => {
    pollingRef.current = false;
    clearTimerRef(pollTimerRef);
    clearTimerRef(deadlineTimerRef);
    requestRef.current?.abort();
    requestRef.current = null;
  }, []);
  const applyResponse = useCallback(
    (response: WarmupResponse): boolean => {
      const local =
        warmingSinceRef.current === null
          ? null
          : Date.now() - warmingSinceRef.current;
      setCurrent(response.status, response.elapsed_ms ?? local);
      if (response.status === "ready") {
        readyAtRef.current = Date.now();
        warmingSinceRef.current = null;
        stopPolling();
        return false;
      }
      if (response.status !== "warming") {
        warmingSinceRef.current = null;
        stopPolling();
        return false;
      }
      return true;
    },
    [setCurrent, stopPolling],
  );

  const schedulePoll = useCallback(() => {
    if (disposedRef.current) return;
    clearTimerRef(pollTimerRef);
    pollTimerRef.current = setTimeout(() => {
      pollTimerRef.current = null;
      pollRef.current();
    }, CONFIG.WARMUP_POLL_MS);
  }, []);
  const runRequest = useCallback(
    async (method: "GET" | "POST") => {
      if (disposedRef.current || !pollingRef.current) return;
      const controller = new AbortController();
      requestRef.current = controller;
      const result = await fetchWarmup(method, controller.signal);
      if (disposedRef.current || result.kind === "aborted") return;
      if (result.kind === "unavailable") {
        setCurrent("unavailable", null);
        stopPolling();
        return;
      }
      if (result.kind === "error") {
        setCurrent("error", null);
        stopPolling();
        return;
      }
      if (!applyResponse(result.response)) return;
      schedulePoll();
    },
    [applyResponse, schedulePoll, setCurrent, stopPolling],
  );

  useEffect(() => {
    pollRef.current = () => void runRequest("GET");
  }, [runRequest]);
  const start = useCallback(() => {
    if (!CONFIG.WARMUP_ENABLED || disposedRef.current || pollingRef.current) {
      return;
    }
    pollingRef.current = true;
    readyAtRef.current = null;
    warmingSinceRef.current = Date.now();
    setCurrent("warming", 0);
    clearTimerRef(deadlineTimerRef);
    deadlineTimerRef.current = setTimeout(() => {
      deadlineTimerRef.current = null;
      if (disposedRef.current) return;
      setCurrent("error", null);
      stopPolling();
    }, CONFIG.WARMUP_TIMEOUT_MS);
    void runRequest("POST");
  }, [runRequest, setCurrent, stopPolling]);

  useEffect(() => {
    disposedRef.current = false;
    clearTimerRef(disposeTimerRef);
    if (!startedRef.current) {
      startedRef.current = true;
      start();
    }
    return () => {
      disposedRef.current = true;
      disposeTimerRef.current = setTimeout(() => {
        disposeTimerRef.current = null;
        stopPolling();
      }, 0);
    };
  }, [start, stopPolling]);

  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState !== "visible") return;
      const readyAt = readyAtRef.current;
      if (readyAt !== null && Date.now() - readyAt > CONFIG.WARMUP_STALE_MS) {
        start();
      }
    };
    const onOnline = () => {
      if (statusRef.current === "error") start();
    };
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("online", onOnline);
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("online", onOnline);
    };
  }, [start]);
  return { status, elapsedMs, start };
}
