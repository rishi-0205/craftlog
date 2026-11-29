export const CONFIG = {
  WS_URL: process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000",
  AUDIO_MIME: "audio/webm;codecs=opus",
  CHUNK_MS: 250,
  SILENCE_THRESHOLD: 10,
  SILENCE_MS: 1500,
  RECONNECT_MAX_ATTEMPTS: 5,
  RECONNECT_BASE_DELAY_MS: 2000,
  DEFAULT_LANG: "hi-IN",
  SEED_DEMO: true,
  SHOW_WORK_AND_BILL: true,
} as const;
