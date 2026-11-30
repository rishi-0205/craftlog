import { z } from "zod";

const WarmupStateSchema = z.enum(["idle", "warming", "ready", "error"]);

const ModelWarmupSchema = z.object({
  status: WarmupStateSchema,
  elapsed_ms: z.number().nullable(),
  error: z.string().nullable(),
});

export const WarmupResponseSchema = z.object({
  status: WarmupStateSchema,
  ready: z.boolean(),
  elapsed_ms: z.number().nullable(),
  last_warmed_at: z.string().nullable(),
  models: z.object({
    llm: ModelWarmupSchema,
    embeddings: ModelWarmupSchema,
  }),
});

export type WarmupState = z.infer<typeof WarmupStateSchema>;
export type WarmupStatus = WarmupState | "unavailable";
export type WarmupResponse = z.infer<typeof WarmupResponseSchema>;

export function parseWarmup(raw: unknown): WarmupResponse | null {
  const result = WarmupResponseSchema.safeParse(raw);
  return result.success ? result.data : null;
}
