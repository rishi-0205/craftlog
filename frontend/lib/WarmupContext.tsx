"use client";

import {
  createContext,
  useCallback,
  useContext,
  useState,
  type ReactNode,
} from "react";
import { useReadyNotification } from "@/lib/useReadyNotification";
import { useWarmup } from "@/lib/useWarmup";
import type { WarmupStatus } from "@/lib/warmup-types";

type WarmupContextValue = {
  status: WarmupStatus;
  elapsedMs: number | null;
  start: () => void;
  modalOpen: boolean;
  dismissModal: () => void;
};

const WarmupContext = createContext<WarmupContextValue | null>(null);

export function WarmupProvider({ children }: { children: ReactNode }) {
  const warmup = useWarmup();
  const [modalDismissed, setModalDismissed] = useState(false);

  useReadyNotification(warmup.status);

  const dismissModal = useCallback(() => {
    setModalDismissed(true);
  }, []);

  const modalOpen = !modalDismissed && warmup.status !== "ready";

  return (
    <WarmupContext.Provider
      value={{ ...warmup, modalOpen, dismissModal }}
    >
      {children}
    </WarmupContext.Provider>
  );
}

export function useWarmupContext(): WarmupContextValue {
  const ctx = useContext(WarmupContext);
  if (!ctx) {
    throw new Error("useWarmupContext must be used inside WarmupProvider");
  }
  return ctx;
}
