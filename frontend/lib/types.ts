import { z } from "zod";

const JobActionSchema = z.object({
  type: z.string(),
  description: z.string(),
});

const JobPartSchema = z.object({
  name: z.string(),
  quantity: z.number(),
  unit: z.string(),
  price: z.number().nullish(),
});

export const JobCardSchema = z.object({
  vehicle_number: z.string().nullish(),
  vehicle_model: z.string().nullish(),
  symptom: z.string().nullish(),
  diagnosis: z.string().nullish(),
  labour_charge: z.number().nullish(),
  total_amount: z.number().nullish(),
  actions: z
    .array(JobActionSchema)
    .nullish()
    .transform((actions) => actions ?? []),
  parts: z
    .array(JobPartSchema)
    .nullish()
    .transform((parts) => parts ?? []),
});

export const ServerMessageSchema = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("transcript"),
    payload: z.object({ text: z.string() }),
  }),
  z.object({
    type: z.literal("agent_text"),
    payload: z.object({ text: z.string(), lang: z.string().optional() }),
  }),
  z.object({
    type: z.literal("thinking"),
    payload: z.object({}),
  }),
  z.object({
    type: z.literal("job_card"),
    payload: JobCardSchema,
  }),
  z.object({
    type: z.literal("saved"),
    payload: z.object({ job_id: z.string() }),
  }),
  z.object({
    type: z.literal("error"),
    payload: z.object({ message: z.string() }),
  }),
]);

export type ServerMessage = z.infer<typeof ServerMessageSchema>;
export type JobCardPayload = z.infer<typeof JobCardSchema>;

export function parseServerMessage(raw: string): ServerMessage | null {
  try {
    const result = ServerMessageSchema.safeParse(JSON.parse(raw));
    return result.success ? result.data : null;
  } catch {
    return null;
  }
}

export type AgentKind = "scribe" | "mentor";

export type ClientMessage =
  | {
      type: "agent";
      payload: { session_id: string; type: AgentKind };
    }
  | {
      type: "audio_chunk";
      payload: { session_id: string; data: string };
    }
  | {
      type: "audio_end";
      payload: { session_id: string };
    }
  | {
      type: "text_input";
      payload: { session_id: string; text: string };
    }
  | {
      type: "confirm";
      payload: { session_id: string; confirmed: boolean };
    };

export function agentSelect(sessionId: string, agent: AgentKind): string {
  const message: ClientMessage = {
    type: "agent",
    payload: { session_id: sessionId, type: agent },
  };
  return JSON.stringify(message);
}

export function audioChunk(sessionId: string, data: string): string {
  const message: ClientMessage = {
    type: "audio_chunk",
    payload: { session_id: sessionId, data },
  };
  return JSON.stringify(message);
}

export function audioEnd(sessionId: string): string {
  const message: ClientMessage = {
    type: "audio_end",
    payload: { session_id: sessionId },
  };
  return JSON.stringify(message);
}

export function textInput(sessionId: string, text: string): string {
  const message: ClientMessage = {
    type: "text_input",
    payload: { session_id: sessionId, text },
  };
  return JSON.stringify(message);
}

export function confirm(sessionId: string, confirmed: boolean): string {
  const message: ClientMessage = {
    type: "confirm",
    payload: { session_id: sessionId, confirmed },
  };
  return JSON.stringify(message);
}
