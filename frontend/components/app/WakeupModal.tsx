"use client";

import { useEffect } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { UI } from "@/lib/strings";

const styles = {
  overlay:
    "absolute inset-0 z-20 flex items-center justify-center overflow-y-auto bg-scrim/60 p-4 backdrop-blur-md",
  card: "flex w-full max-w-full flex-col gap-4 p-5",
  accent: "h-1 w-10 rounded-pill bg-gradient-brand",
  header: "flex flex-col gap-2",
  title: "type-modal-title text-primary italic",
  body: "flex flex-col gap-2.5",
  paragraph: "type-modal-body text-fg",
  actions: "pt-1",
} as const;

type WakeupModalProps = {
  open: boolean;
  onDismiss: () => void;
};

export function WakeupModal({ open, onDismiss }: WakeupModalProps) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onDismiss();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onDismiss]);

  if (!open) return null;

  return (
    <div className={styles.overlay}>
      <Card
        as="section"
        role="dialog"
        aria-modal="true"
        aria-labelledby="wakeup-modal-title"
        className={styles.card}
      >
        <div className={styles.header}>
          <span className={styles.accent} aria-hidden="true" />
          <h2 id="wakeup-modal-title" className={styles.title}>
            {UI.wakeupModal.heading}
          </h2>
        </div>
        <div className={styles.body}>
          {UI.wakeupModal.paragraphs.map((text, index) => (
            <p key={index} className={styles.paragraph}>
              {text}
            </p>
          ))}
        </div>
        <div className={styles.actions}>
          <Button variant="primary" size="md" fullWidth onClick={onDismiss}>
            {UI.wakeupModal.continueBtn}
          </Button>
        </div>
      </Card>
    </div>
  );
}
