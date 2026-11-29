const DEVANAGARI_RE = /[\u0900-\u097F]/;
const MAX_CHUNK_CHARS = 180;
const CHROME_KEEPALIVE_MS = 10000;
const SPEECH_RATE = 0.95;
const MUTED_KEY = "craftlog-muted";

export function detectLang(text: string, lang?: string): string {
  if (lang) return lang;
  return DEVANAGARI_RE.test(text) ? "hi-IN" : "en-IN";
}

export function toSpeakable(text: string): string {
  return text
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/\r?\n\s*\d+\.\s*/g, ". ")
    .replace(/[*_`#~>]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function splitLongPiece(piece: string): string[] {
  const words = piece.split(/\s+/);
  const chunks: string[] = [];
  let current = "";
  for (const word of words) {
    if (!current) current = word;
    else if (current.length + 1 + word.length <= MAX_CHUNK_CHARS) current = `${current} ${word}`;
    else {
      chunks.push(current);
      current = word;
    }
  }
  if (current) chunks.push(current);
  return chunks;
}

export function splitSentences(text: string): string[] {
  const rawPieces = text
    .replace(/([।.?!]+)/g, "$1\n")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter((line) => line.length > 0 && !/^[।.?!\s]+$/.test(line));
  const chunks: string[] = [];
  let current = "";
  for (const piece of rawPieces) {
    if (piece.length > MAX_CHUNK_CHARS) {
      if (current) {
        chunks.push(current);
        current = "";
      }
      chunks.push(...splitLongPiece(piece));
      continue;
    }
    if (!current) current = piece;
    else if (current.length + 1 + piece.length <= MAX_CHUNK_CHARS) current = `${current} ${piece}`;
    else {
      chunks.push(current);
      current = piece;
    }
  }
  if (current) chunks.push(current);
  return chunks;
}

export function pickVoice(
  voices: SpeechSynthesisVoice[],
  lang: string,
): SpeechSynthesisVoice | null {
  const target = lang.toLowerCase();
  const prefix = target.split("-")[0];
  const exact = voices.filter((v) => v.lang.toLowerCase() === target);
  const exactGoogle = exact.find((v) => v.name.includes("Google"));
  if (exactGoogle) return exactGoogle;
  if (exact.length > 0) return exact[0];
  const byPrefix = voices.filter((v) => v.lang.toLowerCase().split("-")[0] === prefix);
  return byPrefix.find((v) => v.name.includes("Google")) ?? byPrefix[0] ?? null;
}

export function getSpeechApi(): SpeechSynthesis | null {
  if (
    typeof window === "undefined" ||
    !("speechSynthesis" in window) ||
    typeof SpeechSynthesisUtterance === "undefined"
  ) {
    return null;
  }
  return window.speechSynthesis;
}

export function loadMutedFlag(): boolean {
  try {
    return localStorage.getItem(MUTED_KEY) === "true";
  } catch {
    return false;
  }
}

export function saveMutedFlag(next: boolean): void {
  try {
    localStorage.setItem(MUTED_KEY, String(next));
  } catch {
    // Persistence is best-effort.
  }
}

export function startChromeSpeechKeepAlive(): () => void {
  if (typeof navigator === "undefined" || typeof window === "undefined") return () => {};
  const ua = navigator.userAgent;
  const desktopChrome = /Chrome\//.test(ua) && !/Android|Mobile|Edg\/|OPR\//.test(ua);
  if (!desktopChrome || !("speechSynthesis" in window)) return () => {};
  const id = setInterval(() => {
    if (window.speechSynthesis.speaking) {
      window.speechSynthesis.pause();
      window.speechSynthesis.resume();
    }
  }, CHROME_KEEPALIVE_MS);
  return () => clearInterval(id);
}

export function queueSpeechChunks(
  synth: SpeechSynthesis,
  chunks: string[],
  lang: string,
  voice: SpeechSynthesisVoice | null,
  onDone: () => void,
): void {
  chunks.forEach((chunk, index) => {
    const utterance = new SpeechSynthesisUtterance(chunk);
    utterance.lang = lang;
    utterance.rate = SPEECH_RATE;
    if (voice) utterance.voice = voice;
    if (index === chunks.length - 1) utterance.onend = onDone;
    utterance.onerror = (event) => {
      if (event.error === "interrupted" || event.error === "canceled") return;
      if (index === chunks.length - 1) onDone();
    };
    synth.speak(utterance);
  });
}
