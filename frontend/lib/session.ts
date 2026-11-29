import type { AgentKind } from "@/lib/types";

export const AGENTS: AgentKind[] = ["scribe", "mentor"];
export const TIMER_KEYS = ["mic", "reply"] as const;
export type TimerKey = (typeof TIMER_KEYS)[number];
export type SessionTimers = Record<
  TimerKey,
  ReturnType<typeof setTimeout> | null
>;

export function createTimers(): Record<AgentKind, SessionTimers> {
  return {
    scribe: { mic: null, reply: null },
    mentor: { mic: null, reply: null },
  };
}

export function clearTimer(
  timers: Record<AgentKind, SessionTimers>,
  agent: AgentKind,
  key: TimerKey,
) {
  const timer = timers[agent][key];
  if (timer) {
    clearTimeout(timer);
    timers[agent][key] = null;
  }
}

export function clearTimers(
  timers: Record<AgentKind, SessionTimers>,
  agent: AgentKind,
) {
  for (const key of TIMER_KEYS) {
    clearTimer(timers, agent, key);
  }
}
