type WebkitAudioWindow = Window & {
  webkitAudioContext?: typeof AudioContext;
};

function getAudioContextCtor(): typeof AudioContext | null {
  if (typeof window === "undefined") return null;
  return (
    window.AudioContext ??
    (window as WebkitAudioWindow).webkitAudioContext ??
    null
  );
}

function scheduleTone(
  ctx: AudioContext,
  freq: number,
  startOffset: number,
  duration: number,
  peakGain: number,
): void {
  const start = ctx.currentTime + startOffset;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = "sine";
  osc.frequency.setValueAtTime(freq, start);

  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.exponentialRampToValueAtTime(peakGain, start + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);

  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(start);
  osc.stop(start + duration + 0.02);
}

export type ReadySoundPlayer = {
  unlock: () => Promise<boolean>;
  play: () => boolean;
  dispose: () => void;
};

export function createReadySoundPlayer(): ReadySoundPlayer {
  let ctx: AudioContext | null = null;

  function ensureContext(): AudioContext | null {
    if (ctx) return ctx;
    const Ctor = getAudioContextCtor();
    if (!Ctor) return null;
    try {
      ctx = new Ctor();
    } catch {
      ctx = null;
    }
    return ctx;
  }

  async function unlock(): Promise<boolean> {
    const audioCtx = ensureContext();
    if (!audioCtx) return false;
    if (audioCtx.state === "suspended") {
      try {
        await audioCtx.resume();
      } catch {
        return false;
      }
    }
    return audioCtx.state === "running";
  }

  function play(): boolean {
    const audioCtx = ensureContext();
    if (!audioCtx || audioCtx.state !== "running") return false;
    try {
      // Soft two-note chime (C6 -> E6) at low gain so it is pleasant and never startling.
      scheduleTone(audioCtx, 1046.5, 0, 0.22, 0.1);
      scheduleTone(audioCtx, 1318.5, 0.11, 0.3, 0.12);
      return true;
    } catch {
      return false;
    }
  }

  function dispose(): void {
    if (!ctx) return;
    const target = ctx;
    ctx = null;
    void target.close().catch(() => {});
  }

  return { unlock, play, dispose };
}
