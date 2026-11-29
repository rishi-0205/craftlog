"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/Button";
import { UI } from "@/lib/strings";

const styles = {
  form: "flex gap-2 border-t border-line bg-bg px-4 py-3",
  input:
    "h-12 flex-1 rounded-tile border border-line bg-surface px-3 type-input text-fg placeholder:text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-bg disabled:opacity-50",
} as const;

type TextComposerProps = {
  onSend: (text: string) => void;
  disabled?: boolean;
};

export function TextComposer({ onSend, disabled = false }: TextComposerProps) {
  const [text, setText] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = text.trim();

    if (!trimmed) {
      return;
    }

    onSend(trimmed);
    setText("");
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      <input
        autoFocus
        type="text"
        aria-label={UI.placeholder}
        placeholder={UI.placeholder}
        className={styles.input}
        value={text}
        disabled={disabled}
        onChange={(event) => setText(event.target.value)}
      />
      <Button
        type="submit"
        size="md"
        disabled={disabled || text.trim().length === 0}
      >
        {UI.send}
      </Button>
    </form>
  );
}
