export function getWsUrl(): string {
  const envUrl = process.env.NEXT_PUBLIC_WS_URL?.trim();
  if (envUrl) return envUrl;
  if (typeof window !== "undefined") {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${window.location.host}`;
  }
  return "ws://localhost:8000";
}

export const CONFIG = {
  AUDIO_MIME: "audio/webm;codecs=opus",
  CHUNK_MS: 250,
  RECONNECT_MAX_ATTEMPTS: 5,
  RECONNECT_BASE_DELAY_MS: 2000,
  DEFAULT_LANG: "hi-IN",
  SHOW_WORK_AND_BILL: true,
  THINKING_TIMEOUT_MS: 120000,
  THINKING_TIMEOUT_COLD_MS: 200000,
  WARMUP_ENABLED: true,
  WARMUP_POLL_MS: 2000,
  WARMUP_TIMEOUT_MS: 600000,
  WARMUP_STALE_MS: 600000,
  SESSION_GRACE_MS: 55000,
  MIN_RECORDING_MS: 700,
  MIN_AUDIO_BYTES: 500,
  MAX_RECORDING_MS: 60000,
} as const;
