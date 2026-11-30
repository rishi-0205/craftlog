"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/icons";
import { UI } from "@/lib/strings";
import type { SocketStatus } from "@/lib/useAgentSocket";
import type { WarmupStatus } from "@/lib/warmup-types";

const styles = {
  base: "flex min-h-12 shrink-0 items-center justify-center gap-3 px-4 text-center type-btn",
  tone: { info: "text-primary", success: "text-success" },
  spinner: "h-4 w-4",
} as const;

const READY_VISIBLE_MS = 2000;
const WARMING_LONG_MS = 8000;

type StatusBarProps = {
  status: SocketStatus;
  error: string | null;
  onRetry: () => void;
  voiceMissing?: boolean;
  warmup: WarmupStatus;
  warmupElapsedMs: number | null;
  isThinking: boolean;
  onWarmupRetry: () => void;
};

export function StatusBar({
  status,
  error,
  onRetry,
  voiceMissing = false,
  warmup,
  warmupElapsedMs,
  isThinking,
  onWarmupRetry,
}: StatusBarProps) {
  const [showReady, setShowReady] = useState(false);
  const previousWarmupRef = useRef(warmup);

  useEffect(() => {
    const previous = previousWarmupRef.current;
    previousWarmupRef.current = warmup;
    if (warmup !== "ready") {
      setShowReady(false);
      return;
    }
    if (previous !== "warming" && previous !== "error") return;
    setShowReady(true);
    const timer = setTimeout(() => setShowReady(false), READY_VISIBLE_MS);
    return () => clearTimeout(timer);
  }, [warmup]);

  const infoClass = `${styles.base} ${styles.tone.info} bg-primary/20`;

  if (status === "connecting") {
    return (
      <div role="status" className={infoClass}>
        <span>{UI.connecting}</span>
      </div>
    );
  }

  if (status === "reconnecting") {
    return (
      <div role="status" className={infoClass}>
        <span>{UI.reconnecting}</span>
      </div>
    );
  }

  if (status === "failed") {
    return (
      <div role="status" className={infoClass}>
        <span>{UI.offline}</span>
        <Button variant="ghost" size="sm" onClick={onRetry}>
          {UI.retry}
        </Button>
      </div>
    );
  }

  if (error) {
    return (
      <div role="status" className={infoClass}>
        <span>{error}</span>
      </div>
    );
  }

  if (warmup === "warming") {
    const long =
      (warmupElapsedMs ?? 0) > WARMING_LONG_MS || isThinking;
    return (
      <div className="flex flex-col gap-4">
        <div className="w-[300px] mx-auto px-2 py-2 bg-inverse/80 type-chat max-w-[85%] whitespace-pre-line break-words rounded-bubble text-on-inverse">
          Our LLMs are hosted on Modal.com and take 3-4 mins to cold start (starting for the first time)
        </div>
        <div role="status" className={infoClass}>
          <Spinner
            className={`${styles.spinner} motion-reduce:animate-none`}
          />
          <span>{long ? UI.warmingLong : UI.warmingUp}</span>
        </div>
      </div>      
    );
  }

  if (warmup === "error") {
    return (
      <div role="status" className={infoClass}>
        <span>{UI.warmError}</span>
        <Button variant="ghost" size="sm" onClick={onWarmupRetry}>
          {UI.retry}
        </Button>
      </div>
    );
  }

  if (voiceMissing) {
    return (
      <div role="status" className={infoClass}>
        <span>{UI.voiceMissing}</span>
      </div>
    );
  }

  if (showReady && warmup === "ready") {
    return (
      <div role="status" className={`${styles.base} ${styles.tone.success}`}>
        <span>{UI.warmReady}</span>
      </div>
    );
  }

  return null;
}
