import { CONFIG } from "@/lib/config";
import { UI } from "@/lib/strings";

const ENCODE_CHUNK_BYTES = 0x8000;

export function pickSupportedMimeType(): string | null {
  if (
    typeof window === "undefined" ||
    typeof MediaRecorder === "undefined" ||
    typeof MediaRecorder.isTypeSupported !== "function" ||
    !navigator.mediaDevices?.getUserMedia
  ) {
    return null;
  }
  for (const candidate of [CONFIG.AUDIO_MIME, "audio/webm"]) {
    if (MediaRecorder.isTypeSupported(candidate)) return candidate;
  }
  return null;
}

export function mapMicError(error: unknown): string {
  if (error instanceof DOMException || error instanceof Error) {
    if (
      error.name === "NotAllowedError" ||
      error.name === "PermissionDeniedError"
    ) {
      return UI.micDenied;
    }
    if (
      error.name === "NotFoundError" ||
      error.name === "DevicesNotFoundError"
    ) {
      return UI.micMissing;
    }
  }
  return UI.genericError;
}

async function blobToBase64(blob: Blob): Promise<string> {
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const parts: string[] = [];
  for (let i = 0; i < bytes.length; i += ENCODE_CHUNK_BYTES) {
    const slice = bytes.subarray(i, i + ENCODE_CHUNK_BYTES);
    parts.push(String.fromCharCode.apply(null, Array.from(slice)));
  }
  return btoa(parts.join(""));
}

export async function blobsToBase64Chunks(blobs: Blob[]): Promise<string[]> {
  const chunks: string[] = [];
  for (const blob of blobs) {
    if (blob.size > 0) chunks.push(await blobToBase64(blob));
  }
  return chunks;
}

export function stopMediaStream(stream: MediaStream | null): void {
  if (!stream) return;
  for (const track of stream.getTracks()) track.stop();
}

export async function ensureLiveStream(
  existing: MediaStream | null,
): Promise<MediaStream> {
  const live =
    existing?.getTracks().some((t) => t.readyState === "live") ?? false;
  if (existing && live) return existing;
  stopMediaStream(existing);
  return navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    },
  });
}

export async function requestWakeLock(): Promise<WakeLockSentinel | null> {
  try {
    if (!("wakeLock" in navigator)) return null;
    return await navigator.wakeLock.request("screen");
  } catch {
    return null;
  }
}

export async function releaseWakeLock(
  sentinel: WakeLockSentinel | null,
): Promise<void> {
  if (!sentinel) return;
  try {
    await sentinel.release();
  } catch {
    // Ignore errors when wake lock is already released by browser.
  }
}
