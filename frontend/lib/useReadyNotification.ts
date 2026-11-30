"use client";

import { useEffect, useRef } from "react";
import { createReadySoundPlayer, type ReadySoundPlayer } from "@/lib/ready-sound";
import type { WarmupStatus } from "@/lib/warmup-types";

export function useReadyNotification(warmupStatus: WarmupStatus): void {
  const playerRef = useRef<ReadySoundPlayer | null>(null);
  const prevStatusRef = useRef<WarmupStatus>(warmupStatus);
  const notifiedRef = useRef(false);
  const pendingRef = useRef(false);

  useEffect(() => {
    const player = createReadySoundPlayer();
    playerRef.current = player;

    const handleInteraction = () => {
      void player.unlock().then((ok) => {
        if (!ok) return;
        window.removeEventListener("pointerdown", handleInteraction, true);
        window.removeEventListener("keydown", handleInteraction, true);
        window.removeEventListener("touchstart", handleInteraction, true);
        if (pendingRef.current && !notifiedRef.current) {
          pendingRef.current = false;
          notifiedRef.current = true;
          void player.play();
        }
      });
    };

    window.addEventListener("pointerdown", handleInteraction, {
      capture: true,
      passive: true,
    });
    window.addEventListener("keydown", handleInteraction, {
      capture: true,
      passive: true,
    });
    window.addEventListener("touchstart", handleInteraction, {
      capture: true,
      passive: true,
    });

    return () => {
      window.removeEventListener("pointerdown", handleInteraction, true);
      window.removeEventListener("keydown", handleInteraction, true);
      window.removeEventListener("touchstart", handleInteraction, true);
      player.dispose();
      playerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const prev = prevStatusRef.current;
    prevStatusRef.current = warmupStatus;

    if (warmupStatus === "warming") {
      notifiedRef.current = false;
      return;
    }

    if (warmupStatus !== "ready" || notifiedRef.current) return;
    if (prev !== "warming" && prev !== "error" && prev !== "idle") return;

    const player = playerRef.current;
    if (!player) return;

    void player.play().then((played) => {
      if (played) {
        notifiedRef.current = true;
        pendingRef.current = false;
      } else {
        pendingRef.current = true;
      }
    });
  }, [warmupStatus]);
}
