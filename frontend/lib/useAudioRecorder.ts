"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  blobsToBase64Chunks,
  ensureLiveStream,
  mapMicError,
  pickSupportedMimeType,
  releaseWakeLock,
  requestWakeLock,
  stopMediaStream,
} from "@/lib/audio-utils";
import { CONFIG } from "@/lib/config";
import { UI } from "@/lib/strings";

type UseAudioRecorderOptions = {
  onFinish: (chunks: string[], durationMs: number) => void;
  onError: (message: string) => void;
};

export function useAudioRecorder({ onFinish, onError }: UseAudioRecorderOptions) {
  const [recording, setRecording] = useState(false);
  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const wakeLockRef = useRef<WakeLockSentinel | null>(null);
  const maxTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pressedRef = useRef(false);
  const cancelledRef = useRef(false);
  const disposedRef = useRef(false);
  const onFinishRef = useRef(onFinish);
  const onErrorRef = useRef(onError);

  useEffect(() => {
    onFinishRef.current = onFinish;
    onErrorRef.current = onError;
  }, [onFinish, onError]);

  const stop = useCallback(() => {
    pressedRef.current = false;
    if (maxTimerRef.current) clearTimeout(maxTimerRef.current);
    maxTimerRef.current = null;
    void releaseWakeLock(wakeLockRef.current);
    wakeLockRef.current = null;
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") recorder.stop();
    if (!disposedRef.current) setRecording(false);
  }, []);

  const cancel = useCallback(() => {
    cancelledRef.current = true;
    stop();
  }, [stop]);

  const release = useCallback(() => {
    cancel();
    stopMediaStream(streamRef.current);
    streamRef.current = null;
  }, [cancel]);

  const start = useCallback(async () => {
    if (recorderRef.current || pressedRef.current) return;
    const mimeType = pickSupportedMimeType();
    if (!mimeType) return onErrorRef.current(UI.micUnsupported);
    pressedRef.current = true;
    cancelledRef.current = false;

    try {
      streamRef.current = await ensureLiveStream(streamRef.current);
    } catch (err) {
      pressedRef.current = false;
      if (!disposedRef.current) onErrorRef.current(mapMicError(err));
      return;
    }

    if (disposedRef.current) {
      stopMediaStream(streamRef.current);
      streamRef.current = null;
      return;
    }
    if (!pressedRef.current || !streamRef.current) return;

    const blobs: Blob[] = [];
    const startedAt = Date.now();
    let recorder: MediaRecorder;
    try {
      recorder = new MediaRecorder(streamRef.current, { mimeType });
    } catch (err) {
      pressedRef.current = false;
      if (!disposedRef.current) onErrorRef.current(mapMicError(err));
      return;
    }
    recorderRef.current = recorder;

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) blobs.push(event.data);
    };
    recorder.onstop = async () => {
      recorderRef.current = null;
      if (disposedRef.current || cancelledRef.current) return;
      const chunks = await blobsToBase64Chunks(blobs);
      if (!disposedRef.current && !cancelledRef.current) {
        onFinishRef.current(chunks, Date.now() - startedAt);
      }
    };

    recorder.start(CONFIG.CHUNK_MS);
    setRecording(true);
    maxTimerRef.current = setTimeout(stop, CONFIG.MAX_RECORDING_MS);
    void requestWakeLock().then((sentinel) => {
      if (!pressedRef.current || disposedRef.current) void releaseWakeLock(sentinel);
      else wakeLockRef.current = sentinel;
    });
  }, [stop]);

  useEffect(() => {
    disposedRef.current = false;
    const handleVisibility = () => {
      if (document.hidden) release();
    };
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      disposedRef.current = true;
      document.removeEventListener("visibilitychange", handleVisibility);
      release();
    };
  }, [release]);

  return { recording, start, stop, cancel, release };
}
