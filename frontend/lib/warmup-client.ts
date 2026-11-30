import { buildHttpUrl } from "@/lib/socket-utils";
import { parseWarmup } from "@/lib/warmup-types";
import type { WarmupResponse } from "@/lib/warmup-types";

export type WarmupFetchResult =
  | { kind: "ok"; response: WarmupResponse }
  | { kind: "unavailable" }
  | { kind: "error" }
  | { kind: "aborted" };

export async function fetchWarmup(
  method: "GET" | "POST",
  signal: AbortSignal,
): Promise<WarmupFetchResult> {
  try {
    const res = await fetch(buildHttpUrl("/warmup"), { method, signal });
    if (res.status === 404) return { kind: "unavailable" };
    if (!res.ok) return { kind: "error" };
    const raw: unknown = await res.json();
    const response = parseWarmup(raw);
    return response ? { kind: "ok", response } : { kind: "error" };
  } catch {
    return signal.aborted ? { kind: "aborted" } : { kind: "error" };
  }
}
