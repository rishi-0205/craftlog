"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CONFIG } from "@/lib/config";
import {
  detectLang,
  getSpeechApi,
  loadMutedFlag,
  pickVoice,
  queueSpeechChunks,
  saveMutedFlag,
  splitSentences,
  startChromeSpeechKeepAlive,
} from "@/lib/speech";

export function useSpeechSynthesis() {
  const [supported, setSupported] = useState(false);
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [targetLang, setTargetLang] = useState<string>(CONFIG.DEFAULT_LANG);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [unlocked, setUnlocked] = useState(false);
  const [muted, setMutedState] = useState(false);

  const voicesRef = useRef<SpeechSynthesisVoice[]>([]);
  const unlockedRef = useRef(false);
  const mutedRef = useRef(false);
  const disposedRef = useRef(false);
  const runIdRef = useRef(0);
  const pendingRef = useRef<{ text: string; lang?: string } | null>(null);

  const playChunks = useCallback(
    (text: string, lang: string | undefined, runId: number, clearFirst: boolean) => {
      const resolvedLang = detectLang(text, lang);
      if (!disposedRef.current) setTargetLang(resolvedLang);
      const synth = getSpeechApi();
      if (!synth || mutedRef.current) return;
      const latest = synth.getVoices();
      const pool = latest.length > 0 ? latest : voicesRef.current;
      if (latest.length > 0 && !disposedRef.current) {
        voicesRef.current = latest;
        setVoices(latest);
      }
      const chunks = splitSentences(text);
      if (chunks.length === 0) return;
      if (clearFirst) synth.cancel();
      if (!disposedRef.current) setIsSpeaking(true);
      queueSpeechChunks(synth, chunks, resolvedLang, pickVoice(pool, resolvedLang), () => {
        if (!disposedRef.current && runIdRef.current === runId) setIsSpeaking(false);
      });
    },
    [],
  );

  const cancel = useCallback(() => {
    runIdRef.current += 1;
    pendingRef.current = null;
    getSpeechApi()?.cancel();
    if (!disposedRef.current) setIsSpeaking(false);
  }, []);

  const speak = useCallback(
    (text: string, lang?: string) => {
      if (mutedRef.current || !getSpeechApi()) return;
      if (!unlockedRef.current) {
        pendingRef.current = { text, lang };
        if (!disposedRef.current) setTargetLang(detectLang(text, lang));
        return;
      }
      playChunks(text, lang, ++runIdRef.current, true);
    },
    [playChunks],
  );

  const unlock = useCallback(() => {
    if (unlockedRef.current) return;
    unlockedRef.current = true;
    if (!disposedRef.current) setUnlocked(true);
    const synth = getSpeechApi();
    if (!synth) return;
    const primer = new SpeechSynthesisUtterance(" ");
    primer.volume = 0;
    synth.speak(primer);
    const pending = pendingRef.current;
    pendingRef.current = null;
    if (pending && !mutedRef.current) {
      playChunks(pending.text, pending.lang, ++runIdRef.current, false);
    }
  }, [playChunks]);

  const setMuted = useCallback(
    (next: boolean) => {
      mutedRef.current = next;
      setMutedState(next);
      saveMutedFlag(next);
      if (next) cancel();
    },
    [cancel],
  );

  useEffect(() => {
    disposedRef.current = false;
    const saved = loadMutedFlag();
    mutedRef.current = saved;
    setMutedState(saved);
    const synth = getSpeechApi();
    if (!synth) return;
    setSupported(true);
    const refresh = () => {
      const list = synth.getVoices();
      voicesRef.current = list;
      if (!disposedRef.current) setVoices(list);
    };
    refresh();
    const onHidden = () => {
      if (document.hidden) cancel();
    };
    synth.addEventListener("voiceschanged", refresh);
    document.addEventListener("visibilitychange", onHidden);
    return () => {
      disposedRef.current = true;
      synth.removeEventListener("voiceschanged", refresh);
      document.removeEventListener("visibilitychange", onHidden);
      cancel();
    };
  }, [cancel]);

  useEffect(() => {
    if (!isSpeaking) return;
    return startChromeSpeechKeepAlive();
  }, [isSpeaking]);

  return {
    speak, cancel, isSpeaking, unlock, unlocked, muted, setMuted,
    voiceMissing: supported && pickVoice(voices, targetLang) === null,
  };
}
