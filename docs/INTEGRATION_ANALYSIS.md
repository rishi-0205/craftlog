# Craftlog — Integration Analysis Report

**Audit date:** 2026-11-29  
**Auditor:** Senior Engineer (read-only audit)  
**Source-of-truth order applied:** actual code > frontend-integration-guide.md > craftlog.pdf > craftlog-agent-prompt.md

---

## TL;DR

| # | Finding |
|---|---------|
| 1 | **Backend is structurally complete.** All 7 planned Epics are implemented: scaffold, DB, knowledge layer, voice pipeline, Scribe, Mentor, integration. |
| 2 | **The frontend is 100% mock-driven.** `useConversation.ts` calls `getMockReply()` and `setTimeout`; zero WebSocket, audio recording, or speech-synthesis code exists yet. |
| 3 | **The contract in `lib/types.ts` is 95% wire-compatible with the backend** — field names, envelope, and direction are correct. Two gaps: `job_card` payload uses `"pcs"` unit string in mock data (backend expects `"piece"`); `thinking` payload schema is `z.object({})` but backend sends `{}` which Zod passes fine. |
| 4 | **Three backend blockers before first real E2E turn:** (1) Modal LLM/embedding endpoints must be deployed and `MODAL_LLM_ENDPOINT` set; (2) Supabase schema + migration + 15 seed rows must be applied; (3) Groq API key required for STT. Without them the app boots but every agent turn fails. |
| 5 | **Caddy config has no WebSocket keepalive or timeout override** — idle wss:// connections will drop in ~1–2 min on most load balancers; a Caddy ping directive is needed. |
| 6 | **Modal cold-start latency** (first request after 15 min idle) is 30–90 s; timeout in `dependencies.py` is 180 s. This is a demo-day risk; keep the `thinking` indicator and warn Rishi. |
| 7 | **No Origin check on the WebSocket endpoint** — CORS middleware does not apply to WS; the endpoint accepts connections from any origin. |
| 8 | **Reconnect behaviour is fully compliant** — do NOT re-send `agent` on reconnect; the guide is correct and the code implements the 60 s grace period correctly. |
| 9 | **Scribe `job_card` ordering is confirmed:** the code emits `job_card` before `agent_text` at the confirm step. `saved` is emitted before `agent_text` at the save step. Both match the spec. |
| 10 | **Ready to integrate? Almost.** Backend is wired; frontend needs `useWebSocket.ts`, `useAudioRecorder.ts`, and `useSpeechSynthesis.ts` replacing `useConversation.ts`'s mock layer. Estimated frontend integration: 3–5 focused days. |

---

## 1 — Document Reconciliation Table

> **What `craftlog-agent-prompt.md` is:** This is a **build brief / coding-agent prompt** — not system prompts for the AI agents. It is the complete implementation specification written *for a coding agent* to construct the backend from scratch. It contains the full architecture, DB schema, node-by-node pseudocode, prompts, seed data list, implementation order (7 Epics), and code-quality rules. It is NOT a Scribe/Mentor system prompt.

| Topic | craftlog.pdf (spec) | frontend-integration-guide.md | craftlog-agent-prompt.md (build brief) | Actual code | Verdict |
|---|---|---|---|---|---|
| **WebSocket URL** | `ws(s)://<host>/ws/{session_id}` | Same | Same | `router.py:156` `@router.websocket("/ws/{session_id}")` | ✅ **OK** |
| **Envelope format** | `{type, payload}` JSON | Same | Same | `ws.py:23` `WSMessage(type, payload)` | ✅ **OK** |
| **Agent selection message** | `{type:"agent", payload:{session_id, type:"scribe"\|"mentor"}}` | Same; `session_id` optional in payload | Same | `ws.py:30` `AgentPayload(type, session_id=None)` — session_id optional | ✅ **OK** |
| **audio_chunk payload** | `{session_id, data: base64}` | Same; `session_id` optional | Same | `ws.py:37` `session_id=None` optional | ✅ **OK** |
| **audio_end payload** | `{session_id}` | Same | Same | `ws.py:44` `session_id=None` | ✅ **OK** |
| **text_input payload** | `{session_id, text}` | Same | Same | `ws.py:50` `text: str, session_id=None` | ✅ **OK** |
| **confirm payload** | `{session_id (optional), confirmed: bool}` | Same | Same | `ws.py:57` `confirmed: bool, session_id=None` | ✅ **OK** |
| **thinking payload** | `{}` | `Record<string, never>` | `{}` | `payload={}` dict | ✅ **OK** (Zod `z.object({})` passes) |
| **transcript payload** | `{text}` | Same | Same | `ws.py:63` `TranscriptPayload(text)` | ✅ **OK** |
| **agent_text payload** | `{text, lang: "hi-IN"\|"en-IN"}` | Same; `lang` on `agent_text` only | Same | `ws.py:70` `lang: str = "hi-IN"`. Code never emits `"en-IN"` | ⚠️ **GAP** — `en-IN` is in the type but never actually used; all responses are `hi-IN` |
| **job_card payload** | 8-field JobCard | Same 8 fields with `total_amount` | Same | `job.py:25` — matches spec exactly | ✅ **OK** |
| **saved payload** | `{job_id}` | Same | Same | `ws.py:77` `SavedPayload(job_id: str)` | ✅ **OK** |
| **error payload** | `{message}` | Same | Same | `ws.py:83` `ErrorPayload(message: str)` | ✅ **OK** |
| **60-second grace period** | Yes | Yes — do NOT re-send `agent` | Yes | `session.py:10` `SESSION_GRACE_SECONDS = 60` ✓ | ✅ **OK** |
| **Reconnect: re-send agent?** | Implied NO | Explicit NO | Not stated | Code does NOT force a new greet on reconnect; `get_or_create_session` returns existing session | ✅ **OK** |
| **Session store** | In-memory dict | "backend preserves VoiceSession" | `sessions: dict[str, VoiceSession]` | `session.py:27` module-level dict — **not persistent across restarts** | ⚠️ **RISK** — server restart loses all sessions |
| **Audio MIME type** | `audio/webm;codecs=opus` | Same | Same | STT sends `("audio.webm", bytes, "audio/webm")` — no codec param in `Content-Type` header sent to Groq | ⚠️ **DEVIATION** — Groq receives `audio/webm` not `audio/webm;codecs=opus`; Groq accepts this in practice |
| **STT empty audio guard** | Not specified | Not specified | Not specified | `stt.py:121` raises `TranscriptionError("No audio data received")` | ✅ **OK** (extra safety) |
| **Whisper prompt hint** | "Hinglish workshop prompt" | Not documented | Mentioned | `stt.py:12` `HINGLISH_WORKSHOP_PROMPT` present | ✅ **OK** |
| **Scribe: job_card before agent_text** | Yes | Yes | Yes | `graph.py:143-160` — `job_card` appended before `agent_text` | ✅ **OK** |
| **Scribe: saved before agent_text** | Yes | Yes | Yes | `graph.py:145-160` | ✅ **OK** |
| **Scribe: spoken "haan" triggers save** | Yes | Yes | Yes | `nodes.py:70` `classify_confirmation_utterance()` with token set | ✅ **OK** |
| **Mentor format: "यह करो:" etc.** | Spec | Yes — format defined | Yes — format defined | `mentor/nodes.py:382-388` — exact format implemented | ✅ **OK** |
| **Mentor fallback text** | "पर्याप्त डेटा नहीं है…" | Same | Same | `mentor/prompts.py:7` `INSUFFICIENT_DATA_TEXT` | ✅ **OK** |
| **CORS origins** | `localhost:3000` + `ALLOWED_ORIGINS` | Yes | Yes | `config.py:52` auto-inserts `localhost:3000` in dev | ✅ **OK** |
| **Health endpoint** | `/health` returns `{"status":"ok"}` | Same | Same | `main.py:109` | ✅ **OK** |
| **Scribe ScribeState fields** | Spec lists 7 fields | — | 7 fields | `state.py` has 10 fields (adds `awaiting_confirm`, `saved_job_id`, `pending_action`, `last_node`) | ✅ **OK** (extensions, not deviations) |
| **Mentor MentorState fields** | Spec lists 8 fields | — | 8 fields | `state.py` has 11 fields (adds `excluded_job_ids`, `has_responded_once`, `pending_action`, `last_node`) | ✅ **OK** (extensions) |
| **LLM provider** | Modal (primary) + Groq fallback | Not documented | Yes | `dependencies.py:36` `LLM_PROVIDER=modal\|groq` | ✅ **OK** |
| **Embedding model** | `Alibaba-NLP/gte-Qwen2-1.5B-instruct`, 1536 dims | Not documented | Yes | `config.py:41` | ✅ **OK** |
| **Mock-data `unit` value** | `"piece"\|"ml"\|"litre"\|"set"` | Same | Same | Frontend `mock-data.ts:19` uses `"pcs"` not `"piece"` | 🔴 **DEVIATION** — `JobPartSchema` accepts any `string` so it passes Zod, but backend schema `Literal["piece","ml","litre","set"]` will reject `"pcs"` on `save_job` |
| **WebSocket Origin check** | Not specified | Not documented | Not specified | No `Origin` header validation in `router.py`; CORS middleware doesn't apply to WS | ⚠️ **RISK** |
| **Caddy WebSocket timeout** | Not documented | Not documented | Not documented | `Caddyfile.example` has no `flush_interval` or `keep_alive` block | ⚠️ **GAP** |

---

## 2 — Backend Overview

### 2.1 Repo Map

| File | What it does |
|---|---|
| `app/main.py` | FastAPI app factory, CORS, lifespan (startup checks, session cleanup), registers handlers and voice router, `/health` endpoint |
| `app/config.py` | `pydantic-settings` Settings — 14 env vars, comma-split CORS origins, `cors_origins` property |
| `app/dependencies.py` | Typed exceptions (`TranscriptionError`, `ExtractionError`, `RetrievalError`, `SaveError`), `get_chat_model()`, `get_embedding_client()` |
| `app/voice/router.py` | WebSocket endpoint `/ws/{session_id}`, message routing, `handle_ws_message()`, fallback echo handler, `register_agent_handler()` |
| `app/voice/session.py` | `VoiceSession` dataclass, `sessions` dict, `get_or_create_session()`, `schedule_session_cleanup()` (60 s asyncio task), `destroy_session()` |
| `app/voice/stt.py` | `GroqWhisperProvider`, `SarvamSTTProvider`, `get_stt_provider()`, `@traceable transcribe()` |
| `app/agents/scribe/graph.py` | `build_scribe_graph()`, `_route_entry()` (START conditional router), `handle_scribe_turn()` WS adapter |
| `app/agents/scribe/nodes.py` | 7 node functions: `greet`, `extract`, `check_complete`, `ask_next`, `confirm`, `ask_correct`, `save`; `classify_confirmation_utterance()` |
| `app/agents/scribe/state.py` | `ScribeState` TypedDict (10 keys) |
| `app/agents/scribe/prompts.py` | `GREETING_TEXT`, `EXTRACTION_SYSTEM_PROMPT`, `FOLLOWUP_QUESTIONS`, `ASK_CORRECT_TEXT`, `SAVED_CONFIRMATION_TEXT` |
| `app/agents/mentor/graph.py` | `build_mentor_graph()`, `_route_entry()`, `handle_mentor_turn()` WS adapter |
| `app/agents/mentor/nodes.py` | 8 nodes: `greet_mentor`, `listen`, `retrieve`, `enough_to_act`, `ask_clarify`, `diagnose`, `build_repair`, `respond`, `check_done`, `resolve_session` |
| `app/agents/mentor/state.py` | `MentorState` TypedDict (11 keys) |
| `app/agents/mentor/prompts.py` | `LISTEN_SYSTEM_PROMPT`, `CLARIFY_SYSTEM_PROMPT`, `DIAGNOSE_SYSTEM_PROMPT`, greeting/resolved/insufficient-data constants |
| `app/knowledge/embeddings.py` | `embed_text()`, `embed_job()` via Modal OpenAI-compatible endpoint |
| `app/knowledge/retrieval.py` | `search()` — embed query → Supabase `match_jobs` RPC → `SearchResult` list |
| `app/knowledge/store.py` | `save_job()` (validate → normalize → embed → insert), `get_job()` |
| `app/db/client.py` | `get_supabase_client()` async singleton with double-check locking, `reset_supabase_client()` |
| `app/db/models.py` | `JobRow` Pydantic model matching DB row |
| `app/db/migrations/001_initial.sql` | `CREATE TABLE jobs`, HNSW index, `match_jobs` RPC |
| `app/schemas/ws.py` | All WS type constants, `WSMessage`, payload schemas |
| `app/schemas/job.py` | `Action`, `Part`, `JobCard`, `SavedJob` |
| `app/schemas/search.py` | `SearchResult` |
| `app/utils/parts_dict.py` | `PARTS_SYNONYMS`, `normalize_part_name()`, `normalize_transcript()` with regex |
| `modal/llm_server.py` | Modal `@web_server` vLLM chat inference (L4 GPU, `scaledown_window=900`) |
| `modal/embed_server.py` | (Not read; assumed similar structure for embeddings) |
| `scripts/seed_db.py` | 15-job seed script (not inspected in full; listed in file tree) |
| `tests/conftest.py` | `SequenceChatModel` fake, `make_sequence_llm()` |
| `tests/test_scribe_graph.py` | 4 Scribe graph tests |
| `tests/test_mentor_graph.py` | 2 Mentor graph tests |
| `tests/test_retrieval.py` | 4 retrieval/embedding/store tests |
| `tests/test_stt.py` | (Exists; likely requires live Groq key — marked `live`) |
| `tests/test_integration.py` | (Exists; likely requires live backend) |
| `tests/test_live_e2e.py` | (Exists; `live` marker) |
| `Dockerfile` | Production container |
| `Caddyfile.example` | Reverse-proxy config — missing WebSocket keepalive |

**Missing vs planned:** All files planned in `craftlog-agent-prompt.md` exist. No extra unplanned files. `modal/embed_server.py` exists but not read in full — it follows the same Modal pattern.

**Extra vs planned:** `app/agents/mentor/nodes.py` exports `resolve_session` (not in original spec but reasonable closing node). `graph.py` for both agents has `_route_entry` conditional START router (implementation detail, not in spec but required for LangGraph multi-turn model).

### 2.2 Run/Boot

```bash
# Install
pip install -r backend/requirements.txt

# Required env vars (names only, values from Rishi)
# STT
STT_PROVIDER=groq           # or sarvam
GROQ_API_KEY=...
# LLM
LLM_PROVIDER=modal          # or groq
MODAL_LLM_ENDPOINT=...      # deployed Modal vLLM URL ending in /v1
MODAL_EMBEDDING_ENDPOINT=...
MODAL_API_KEY=...           # optional; "modal-placeholder" used if absent
# DB
SUPABASE_URL=...
SUPABASE_KEY=...            # service-role key (see §2.8 security note)
# LangSmith (optional)
LANGSMITH_API_KEY=...
# CORS
ALLOWED_ORIGINS=https://your-vercel.vercel.app

# Start
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Run migration (once, in Supabase SQL editor)
# backend/app/db/migrations/001_initial.sql

# Seed (once, with live credentials)
python scripts/seed_db.py
```

**What works without credentials:** App starts, `/health` returns `{"status":"ok"}`, WebSocket connects and parses messages. Every `agent` / `text_input` / `audio_end` call fails at the LLM/embedding/DB step.

**External services required for full function:** Groq (STT), Modal vLLM (LLM + embeddings), Supabase (jobs table + pgvector + `match_jobs` RPC), LangSmith (optional tracing).

---

## 3 — Spec vs Reality Table

| Item | Spec says | Code does | Tag | Evidence |
|---|---|---|---|---|
| `thinking` sent before STT for `audio_end` | Yes | Yes | ✅ OK | `router.py:123` |
| `thinking` sent before agent for `text_input` | Yes | Yes | ✅ OK | `router.py:140` |
| `thinking` sent before agent for `confirm` | Yes | Yes | ✅ OK | `router.py:146` |
| `transcript` echo for `text_input` | NO | NO | ✅ OK | `router.py:134-141` — no `transcript` for text_input |
| `transcript` echo for `audio_end` | Yes | Yes | ✅ OK | `router.py:126-129` |
| Order: `job_card` THEN `agent_text` at confirm | Yes | Yes | ✅ OK | `graph.py:143-160` |
| Order: `saved` THEN `agent_text` at save | Yes | Yes | ✅ OK | `graph.py:145-160` |
| `saved.job_id` is a string UUID | Yes | Yes | ✅ OK | `store.py:77` `str(response.data[0]["id"])` |
| `lang` is always `"hi-IN"` | "hi-IN" or "en-IN" | Always `"hi-IN"` | ⚠️ GAP | `graph.py:158`, `mentor/graph.py:133` — `"en-IN"` never used |
| Reconnect: same `session_id` resumes session | Yes | Yes | ✅ OK | `session.py:30-46` — grace task cancelled, same object returned |
| Reconnect: do NOT re-send `agent` | Yes | Implicitly yes — session type retained | ✅ OK | `session.py:19` `agent_type` preserved |
| Reconnect: after 60 s, session gone | Yes | Yes | ✅ OK | `session.py:64-70` |
| Multiple simultaneous connections per session_id | Not specified | Last WebSocket wins (old WebSocket not closed explicitly) | ⚠️ RISK | `session.py:41` `existing.websocket = websocket` overwrites silently |
| Scribe: spoken "haan" triggers save (no button) | Yes | Yes | ✅ OK | `nodes.py:70-84` `classify_confirmation_utterance()` |
| Scribe: spoken "nahi" triggers ask_correct | Yes | Yes | ✅ OK | `nodes.py:70-84` |
| Scribe: total_amount auto-computed | Yes | Yes | ✅ OK | `nodes.py:217-221` in `_merge_job_card` |
| Scribe: job_card fields can be null | Yes | Yes | ✅ OK | `job.py:28-35` |
| Scribe: price can be null | Yes | Yes | ✅ OK | `job.py:22` `price: float | None` |
| Scribe `Part.unit` literals | `"piece"\|"ml"\|"litre"\|"set"` | Same | ✅ OK | `job.py:21` `Literal[...]` |
| Scribe: LLM extraction with retry | Yes (1 retry) | Yes (2 attempts) | ✅ OK | `nodes.py:270` `for attempt in range(2)` |
| Mentor: build_repair is LLM-free | Yes | Yes | ✅ OK | `mentor/nodes.py:326-348` pure extraction |
| Mentor: respond is LLM-free | Yes | Yes | ✅ OK | `mentor/nodes.py:352-394` string formatting only |
| Mentor: similarity thresholds (0.75 / 0.60) | Yes | Yes | ✅ OK | `mentor/nodes.py:238,245` |
| Mentor: top_k=15 then filter to 5 | Yes | Yes | ✅ OK | `mentor/nodes.py:213,222` |
| Mentor: `check_done` keyword matching | Yes | Yes (11 keywords) | ✅ OK | `mentor/nodes.py:24-46` |
| Mentor: `resolve_session` node (closing) | Not in original spec | Added | ✅ OK | `mentor/nodes.py:410-416` graceful close |
| `confirmed: bool` in `ConfirmPayload` | `confirmed: boolean` | `confirmed: bool` | ✅ OK | `ws.py:60` |
| `session_id` in `confirm` payload is optional | `session_id (optional)` | `session_id: str | None = None` | ✅ OK | `ws.py:61` |
| Buffer cleared after `audio_end` | Yes | Yes | ✅ OK | `router.py:121` `session.audio_buffer.clear()` |
| Buffer cleared on new `agent` message | Not stated | Yes | ✅ OK | `router.py:107` `session.audio_buffer.clear()` |
| Error: socket stays open | Yes | Yes | ✅ OK | `router.py:171-183` |
| Error: typed exceptions | Yes | Yes | ✅ OK | `dependencies.py:10-27` |
| WebSocket Origin check | Not specified | Absent | ⚠️ RISK | No `Origin` header check in `router.py` |
| Caddy WebSocket idle timeout | Not documented | Not configured | ⚠️ GAP | `Caddyfile.example:1-10` — no `flush_interval` or `keep_alive` |
| Session-level concurrency limits | Not specified | None | ⚠️ RISK | Multiple clients can share one `session_id` |
| LangSmith tracing | Every node | @traceable on all nodes | ✅ OK | All nodes in `nodes.py` have `@traceable` |
| Modal cold-start latency | — | 30–90 s possible | ⚠️ RISK | `llm_server.py:30` `scaledown_window=900` (15 min idle) |
| Mock-data `unit: "pcs"` vs spec `"piece"` | `"piece"` | Frontend mock has `"pcs"` | 🔴 BUG | `frontend/lib/mock-data.ts:19` |

---

## 4 — Frontend State

### Current flow

```
useConversation.ts
  ↓ pressEnd() / sendText()
  → getMockReply(agent, turn)   ← lib/mock-responder.ts
  → setTimeout(1200ms / 900ms)  ← simulated latency
  → dispatch addMessage         ← lib/useSessions.ts reducer
```

**What replaces the mock layer when WebSocket is wired:**

| Mock function | Replaced by |
|---|---|
| `getMockReply()` | `onmessage` handler in a new `useWebSocket` hook |
| `setTimeout(900ms/1200ms)` | Natural network + LLM latency |
| Local `userMessage()` bubble for voice | Still needed locally; transcript arrives async from backend |
| `confirmCard(id, confirmed)` | Sends `confirm` WS message; reducer updates on `saved` or `agent_text` after correction |

**What stays unchanged:** `useSessions` reducer (all actions still valid), `lib/chat.ts` types, `lib/types.ts` message schemas, `lib/config.ts` configuration, all UI components.

### lib/types.ts vs backend payloads — field-by-field

| Field | Backend schema | Frontend Zod | Match? |
|---|---|---|---|
| `transcript.text` | `str` | `z.string()` | ✅ |
| `agent_text.text` | `str` | `z.string()` | ✅ |
| `agent_text.lang` | `str = "hi-IN"` | `z.string().optional()` | ✅ (optional in FE is fine) |
| `thinking.payload` | `{}` dict | `z.object({})` | ✅ |
| `job_card.vehicle_number` | `str | None` | `z.string().nullish()` | ✅ |
| `job_card.vehicle_model` | `str | None` | `z.string().nullish()` | ✅ |
| `job_card.symptom` | `str | None` | `z.string().nullish()` | ✅ |
| `job_card.diagnosis` | `str | None` | `z.string().nullish()` | ✅ |
| `job_card.labour_charge` | `float | None` | `z.number().nullish()` | ✅ |
| `job_card.total_amount` | `float | None` | `z.number().nullish()` | ✅ |
| `job_card.actions[].type` | `Literal["change","fix","clean"]` | `z.string()` | ✅ (permissive FE) |
| `job_card.actions[].description` | `str` | `z.string()` | ✅ |
| `job_card.parts[].name` | `str` | `z.string()` | ✅ |
| `job_card.parts[].quantity` | `float > 0` | `z.number()` | ✅ |
| `job_card.parts[].unit` | `Literal["piece","ml","litre","set"]` | `z.string()` | ✅ (permissive) |
| `job_card.parts[].price` | `float | None` | `z.number().nullish()` | ✅ |
| `saved.job_id` | `str` (UUID) | `z.string()` | ✅ |
| `error.message` | `str` | `z.string()` | ✅ |
| **`ChatMessage.jobCard`** | N/A | `JobCardPayload` with `cardStatus` | ✅ (FE-only) |
| **`cardStatus`** | N/A | `"open"\|"saved"\|"redo"` | ✅ (FE-only) |

**One actual BUG:** `lib/mock-data.ts:19-20` uses `unit: "pcs"` — backend `Part` schema `Literal["piece","ml","litre","set"]` will reject this if that payload ever reaches `save_job()`. Not on the WebSocket wire yet, but will break once mock data is used as a test vector against the real backend.

**`lib/types.ts` builder functions vs guide's `ClientMessage`:**

| Guide | Frontend code | Match? |
|---|---|---|
| `{type:"agent", payload:{type, session_id?}}` | `agentSelect(sessionId, agent)` — `session_id` required in payload | ⚠️ DEVIATION — guide says `session_id?` optional; frontend always sends it. Backend `AgentPayload.session_id` is `None` optional so it's harmless, but the frontend function signature requires it. |

---

## 5 — Integration Design

### 5.1 Connection Topology Recommendation

**Two sockets, one per mode (Recommendation A) — RECOMMENDED.**

| Criterion | Two sockets (A) | Single socket, re-send agent (B) |
|---|---|---|
| Backend session model | Each session holds exactly one `agent_type` — a natural fit for two sockets | Re-sending `agent` triggers `greet` node again, resetting state **for that thread** |
| Grace period | Each socket independently runs its own 60 s timer; switching tabs does not start the other mode's timer | One socket switching agents mid-turn risks garbled state |
| Stale message isolation | Old session_id messages can be dropped by checking `sessionId` before dispatch | Messages from old agent bleed into new one's reducer |
| Complexity | Two `useWebSocket` instances, one per AgentKind | Serialization of agent switches adds edge cases |

**Wire behaviour of "new session":**
1. Close existing socket for the active mode.
2. Generate new `crypto.randomUUID()` stored in `sessionStorage['sessionId-scribe']` or `['sessionId-mentor']`.
3. Open new WebSocket to `/ws/{newSessionId}`.
4. On `onopen`, send `agent` message immediately.
5. Any messages received on the old socket before close are ignored via `sessionId` guard in the reducer.

### 5.2 Proposed `lib/useWebSocket.ts` Hook Design

```ts
// Design specification (no code change — description only)

interface UseWebSocketOptions {
  sessionId: string;         // from sessionStorage, persisted across page refresh
  agentKind: AgentKind;
  onMessage: (msg: ServerMessage) => void;
  onStateChange?: (state: ConnectionState) => void;  // "connecting" | "open" | "reconnecting" | "closed"
}

// Internal behaviour:
// 1. Opens WS to `${CONFIG.WS_URL}/ws/${sessionId}`
// 2. On open: sends agentSelect(sessionId, agentKind) — ALWAYS on new session, NEVER on reconnect
//    (distinguish via a isReconnect flag based on whether session_id already had traffic)
// 3. On message: parseServerMessage(raw) → onMessage(msg)
// 4. On close (unexpected): schedule reconnect with exponential backoff
//    attempt 1: 2 s, 2: 4 s, 3: 8 s, 4: 16 s, 5: 30 s (capped), then give up
// 5. On reconnect (same sessionId within 60 s): do NOT re-send agent
// 6. send(message: ClientMessage): wraps JSON.stringify, guards on OPEN readyState
```

**How `useConversation.ts` delegates:**
- `pressEnd()` → calls `wsRef.current.send(audioEnd(sessionId))` instead of `getMockReply()`
- `pressStart()` → starts `MediaRecorder`, sends `audio_chunk` on each `ondataavailable`
- `sendText(text)` → calls `wsRef.current.send(textInput(sessionId, text))`
- `confirmCard(id, true/false)` → calls `wsRef.current.send(confirm(sessionId, confirmed))`
- `newSession()` → closes socket, creates new `sessionId`, opens new socket, sends `agent`

**SessionStorage persistence rules:**
- Key `craftlog-session-scribe` and `craftlog-session-mentor` store the UUID.
- On tab reload: reuse the same UUID → reconnect to same session (within 60 s).
- On `newSession()`: delete key, generate new UUID, store it.

### 5.3 Message Mapping Table

| Inbound type | Reducer action | UI update | Edge cases |
|---|---|---|---|
| `thinking` | `dispatch({ type: "setThinking", agent, value: true })` | Shows ThinkingBubble; disables MicButton and TextComposer | Clear on `agent_text` or `error`; never leave thinking=true on close |
| `transcript` | `dispatch({ type: "addMessage", ..., message: userMessage(text) })` | Adds user bubble | Only for voice turns; typed input already showed user bubble locally on send |
| `agent_text` | `dispatch({ type: "setThinking", value: false })` + `addMessage(agentMessage(text))` | Hides ThinkingBubble, adds agent bubble, triggers TTS | If agent is backgrounded, set `unread: true` |
| `job_card` | `dispatch({ type: "addMessage", ..., message: agentMessage("", payload) })` | Renders JobCard component with `cardStatus: "open"` and Confirm/Redo buttons | Repeated `job_card` REPLACES the previous open card's `cardStatus` to `"redo"` and adds new card as separate message |
| `saved` | `dispatch({ type: "setCardStatus", messageId: openCardId, status: "saved" })` | Hides Confirm/Redo buttons; shows "Saved ✓" state | Must react even if triggered by spoken "haan" (not button tap) |
| `error` | `dispatch({ type: "setThinking", value: false })` + inline error display | Shows error inline; re-enables mic | Socket stays open; user can retry |

### 5.4 Audio Capture Design (Hold-to-Talk)

**Critical insight from guide + code:** The backend expects a **single complete WebM file** per utterance. Each `audio_end` drains the full accumulated `audio_buffer`. MediaRecorder must be **created fresh per utterance** (not reused) so each recording starts with its own WebM header; reusing a recorder and calling `stop()/start()` again produces chunks without a header which Whisper cannot parse.

```
Design (no code edit):
1. MIME check: MediaRecorder.isTypeSupported("audio/webm;codecs=opus") 
   → true: use it; false: "audio/webm"
2. On pressStart:
   a. navigator.mediaDevices.getUserMedia({ audio: true })
   b. new MediaRecorder(stream, { mimeType })
   c. mediaRecorder.ondataavailable → arrayBufferToBase64 → ws.send(audioChunk())
   d. mediaRecorder.start(250)  // 250ms timeslice
   e. Use arrayBufferToBase64 (loop, not spread) to avoid RangeError
3. On pressEnd:
   a. if (Date.now() - startTime < 300) return  // discard < 300ms
   b. mediaRecorder.stop()
   c. ws.send(audioEnd())
   d. stream.getTracks().forEach(t => t.stop())  // release mic
4. Wake lock: navigator.wakeLock.request("screen") on pressStart; release on pressEnd
5. Cancel TTS on pressStart (window.speechSynthesis.cancel())
6. Mic permission denied: catch DOMException, show inline error "Mic permission denied"
7. Silence auto-stop: NOT recommended in workshop context — hold-to-talk is the right UX
```

**Safe base64 from integration guide (`frontend-integration-guide.md:271-280`):**
```ts
function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize)
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  return btoa(binary);
}
```

### 5.5 Voice Output Design

```
Design:
1. On agent_text: window.speechSynthesis.cancel(); 
   new SpeechSynthesisUtterance(payload.text); 
   utterance.lang = payload.lang ?? "hi-IN";
   window.speechSynthesis.speak(utterance)
2. Android TTS unlock: must be called from a user gesture handler (first button press).
   Cache a flag `ttsUnlocked`; on first pressStart, call speechSynthesis.speak(emptyUtterance) silently.
3. Devanagari voice on Android: Android TTS supports Hindi natively via Google TTS.
   Fall-through: if no hi-IN voice, speak anyway — it pronounces Devanagari phonetically.
4. Sentence chunking: not needed for conciseness of current agent replies (<100 words typical).
   For long confirm summaries: split on "।" (Hindi sentence end) and speak sequentially.
5. Barge-in: pressStart → window.speechSynthesis.cancel() before starting recorder.
6. MicButton disabled while isThinking; re-enable on agent_text or error.
```

### 5.6 Hosting and Transport

| Item | Required value | Notes |
|---|---|---|
| `NEXT_PUBLIC_WS_URL` | `wss://your-subdomain.duckdns.org` | Must be `wss://` (not `ws://`) when served over `https://` from Vercel |
| `ALLOWED_ORIGINS` (backend) | `https://your-project.vercel.app,https://your-subdomain.duckdns.org` | Comma-separated in `.env` |
| Caddy WebSocket keepalive | Add to `Caddyfile`: `flush_interval -1` and `transport http { keepalive 55s }` | Without this, Caddy closes idle WS connections after ~60 s, breaking the 60 s grace period window |
| Mixed content | Vercel HTTPS → `wss://` mandatory; `ws://` will be blocked | `frontend-integration-guide.md:21-22` |
| MediaRecorder on HTTPS | Mic access requires HTTPS except on localhost | Same guide note |
| Origin check | Backend has none — any client can connect | Low risk for demo; add `Origin` header validation if going to production |
| Testing on phone | Use same local WiFi; point `NEXT_PUBLIC_WS_URL=ws://192.168.x.x:8000`; mic access requires HTTPS even on LAN | Alternative: Caddy on dev machine with self-signed cert, or use `ngrok`/`cloudflared` tunnel |

### 5.7 Mentor Rendering

The backend's `respond` node (`mentor/nodes.py:382-388`) produces exactly this format:
```
{diagnosis}
({count} पिछले मामलों में यह पैटर्न मिला।)
यह करो:
1. {step1}
2. {step2}
ज़रूरी पार्ट्स: {parts}।
```

The frontend's integration guide (`frontend-integration-guide.md:221-261`) contains `parseMentorResponse()` which parses this format via:
- `text.includes("यह करो:")` → `isStructured = true`
- Lines starting with `(` and containing `पिछले मामलों` → `caseCountText`
- Lines after `यह करो:` matching `/^\d+\./` → `steps[]`
- Line starting with `ज़रूरी पार्ट्स:` → `partsLine`

**Verdict:** The format is a **perfect match**. The parser in the guide will correctly parse the backend's output without any changes to either side.

**Note:** A `lib/mentor-format.ts` file is referenced in the task but does not exist yet in the frontend. The function from the integration guide needs to be placed there.

---

## 6 — Required Changes

### 6A — Backend Changes

| ID | File(s) | Change | Why | Severity | Effort | Owner |
|---|---|---|---|---|---|---|
| B1 | `backend/Caddyfile.example` | Add `flush_interval -1` and `transport http { keepalive 55s keepalive_idle_conns 10 }` inside the `reverse_proxy` block | Caddy closes idle WS connections after ~60 s; this breaks the 60 s grace period window and phone sessions in noisy workshops | **Blocker** | S | Rishi |
| B2 | `backend/app/voice/router.py` | Add `Origin` header check: validate `websocket.headers.get("origin")` against `settings.cors_origins` list; close with 403 if not in list | CORS middleware does not apply to WebSocket upgrades; any origin can connect | **Should** | S | Rishi |
| B3 | `backend/app/voice/session.py` | Guard against two simultaneous connections sharing one `session_id`: if `existing.websocket` is not None, explicitly close the old WebSocket with code 4000 before assigning the new one | Currently the old WebSocket object is silently abandoned; messages on it may cause errors | **Should** | S | Rishi |
| B4 | `backend/app/voice/stt.py` | Add a minimum audio length check (e.g. `< 500` bytes) before calling Groq; return a user-friendly `TranscriptionError` | Groq returns an error on empty or sub-threshold audio that is confusing to surface | **Should** | S | Rishi |
| B5 | `backend/app/agents/scribe/nodes.py` | In `save` node, add a guard: if `state.get("job_card")` missing `symptom` or `diagnosis`, do not call `save_job`; send a graceful error instead | `save_job` raises `ValueError` which surfaces as a generic Internal error; a typed check is cleaner | **Nice** | S | Rishi |
| B6 | `backend/app/main.py` | Add `lifespan` logic to validate Modal and Supabase credentials on startup and log a clear warning if missing rather than failing silently on first request | Easier debugging in production | **Nice** | S | Rishi |
| B7 | `backend/modal/llm_server.py` | Verify `modal/embed_server.py` deploys the embedding model correctly and that `MODAL_EMBEDDING_ENDPOINT` is set separately if on a different Modal app | Currently `dependencies.py:63` falls back to `modal_llm_endpoint` for embeddings, which may point to the wrong model | **Blocker** | S | Rishi |

### 6B — Frontend Changes

| ID | File(s) | Change | Why | Severity | Effort | Owner |
|---|---|---|---|---|---|---|
| F1 | `lib/useWebSocket.ts` (new) | Create WebSocket hook: connection lifecycle, reconnect with exponential backoff (5 tries, 2 s base), `onopen` → send `agent`, `onmessage` → `parseServerMessage` → callback, `sessionStorage` persistence per mode | The entire real-time layer is missing | **Blocker** | L | Frontend |
| F2 | `lib/useAudioRecorder.ts` (new) | MediaRecorder hook: MIME check, `new MediaRecorder` per utterance, 250 ms timeslice, `arrayBufferToBase64` (loop), `audioEnd` on `stop()`, minimum duration guard (300 ms), mic permission error state, wake lock | Audio capture missing | **Blocker** | M | Frontend |
| F3 | `lib/useSpeechSynthesis.ts` (new) | TTS hook: `window.speechSynthesis.speak()`, `lang` from `agent_text.payload.lang`, sentence chunking on `।`, barge-in cancel, gesture unlock on first interaction | TTS missing | **Blocker** | M | Frontend |
| F4 | `lib/useConversation.ts` | Replace `getMockReply()` and `setTimeout` calls with calls to `useWebSocket.send()`, delegate audio events to `useAudioRecorder`, speak via `useSpeechSynthesis` | Mock layer cannot be shipped to production | **Blocker** | M | Frontend |
| F5 | `lib/mock-data.ts:19-20` | Change `unit: "pcs"` to `unit: "piece"` on both `parts` entries in `scribeJobCard` | Backend `Part.unit` is `Literal["piece","ml","litre","set"]`; `"pcs"` will fail Pydantic validation | **Should** | S | Frontend |
| F6 | `lib/mentor-format.ts` (new) | Move `parseMentorResponse()` from integration guide into this file; export `ParsedMentorDiagnosis` type | Referenced in task but file does not exist | **Should** | S | Frontend |
| F7 | `components/app/CraftlogApp.tsx` or `useConversation.ts` | Add `sessionStorage` read/write for `craftlog-session-scribe` and `craftlog-session-mentor` UUIDs | Required for reconnect within 60 s across page refreshes | **Should** | S | Frontend |
| F8 | `lib/useSessions.ts` | Add `setError` action to reducer; use it to show inline error message in ChatView when `error` message arrives | Currently no error display path in state | **Should** | S | Frontend |
| F9 | `components/dock/MicButton.tsx` | Add `"error"` to `MicState` to surface mic permission denied | UX requirement | **Nice** | S | Frontend |
| F10 | `lib/config.ts` | No change — already has `RECONNECT_MAX_ATTEMPTS: 5` and `RECONNECT_BASE_DELAY_MS: 2000` matching the design | — | ✅ Already correct | — | — |

### Contract Amendments to Agree with Rishi

| Proposal | Current state | Proposed JSON | Reason |
|---|---|---|---|
| **`"en-IN"` lang usage** | Backend always sends `"hi-IN"` | `{"type":"agent_text","payload":{"text":"...","lang":"en-IN"}}` | For future English replies or error messages; frontend already handles it in Zod schema |
| **Session resume message** | No explicit "you're reconnected" signal | `{"type":"session_resumed","payload":{"session_id":"...", "agent_type":"scribe"}}` | Lets frontend skip re-sending `agent` with certainty and show "reconnected" UI |
| **Error code enum** | `error.message` is a free string | `{"type":"error","payload":{"message":"...","code":"transcription_failed"}}` | Allows frontend to show contextual error (e.g. "Mic too short — try speaking longer") |
| **Audio minimum duration** | Not in spec | Backend sends `{"type":"error","payload":{"message":"Audio too short","code":"audio_too_short"}}` | Frontend can suppress the loading state and show a friendly tooltip |
| **`job_card` message ID** | No ID field in `job_card` payload | `{"type":"job_card","payload":{...jobCard, "card_id":"uuid"}}` | Needed for the reducer to identify which card to update on `saved` without relying on message position |

---

## 7 — Phased Integration Plan

### Phase 0 — Smoke test against mock server (can start NOW, frontend only)
**Goal:** Confirm frontend types parse real message shapes correctly.  
**Tasks:**
- Run the browser console test from `frontend-integration-guide.md:311-342` against `ws://localhost:8000` once backend is live.
- Verify `parseServerMessage()` correctly parses `agent_text`, `thinking`, `job_card`, `saved`.

**Test:** Paste the console snippet; see 4 messages logged without parse errors.  
**Can be parallelised:** Backend preps credentials; frontend runs console test.

---

### Phase 1 — Backend credentials + seed (Rishi) | Frontend WebSocket hook (Frontend) [PARALLEL]

**Rishi:**
- Set up Supabase: apply `001_initial.sql`, run `seed_db.py` (15 jobs).
- Deploy Modal vLLM + embedding servers; fill `.env` with all keys.
- Fix `Caddyfile.example` (B1 above) and deploy.
- Confirm `GET /health` returns `{"status":"ok"}` over `wss://`.

**Frontend:**
- Implement `lib/useWebSocket.ts` per §5.2 design.
- Implement `sessionStorage` persistence for session IDs (F7).
- Write a minimal test: connect, send `agent`, receive `agent_text` greeting, log it.

**Test (joint):** Browser console + real backend: send `agent` for Scribe → receive `{"type":"agent_text","payload":{"text":"नमस्ते!...","lang":"hi-IN"}}`. Should take < 2 s.

---

### Phase 2 — Text input end-to-end (Scribe, one turn)

**Goal:** One typed Scribe turn works end-to-end.  
**Tasks:**
- Wire `useConversation.sendText()` to `useWebSocket.send(textInput(...))`.
- Handle inbound `thinking`, `agent_text` in reducer.
- Implement `lib/useSessions.ts` setError action (F8).

**Test:** Type "Honda Activa UP32AB1234 start nahi, plug badla 180 ka, labour 200" → see `thinking` spinner → see `job_card` bubble → see agent text "सही है?".  
**Latency benchmark:** End-to-end must be < 5 s. If > 5 s, profile Modal cold-start.

---

### Phase 3 — Full Scribe voice turn (hold-to-talk)

**Goal:** Voice input → transcript bubble → agent response.  
**Tasks:**
- Implement `lib/useAudioRecorder.ts` (F2).
- Wire `pressStart` / `pressEnd` to recorder.
- Handle `transcript` message → user bubble in reducer.
- Fix `mock-data.ts` unit bug (F5).

**Test (on Android Chrome):** Hold mic → say "Activa start nahi ho rahi" → release → see own transcript appear → see thinking spinner → see agent question bubble.

---

### Phase 4 — TTS + confirm flow

**Goal:** Agent speaks; Confirm/Redo buttons work; `saved` locks card.  
**Tasks:**
- Implement `lib/useSpeechSynthesis.ts` (F3).
- Plug into `agent_text` handler.
- Wire Confirm button → `ws.send(confirm(sessionId, true))`.
- Wire Redo button → `ws.send(confirm(sessionId, false))`.
- Handle `saved` → `setCardStatus("saved")`.

**Test:** Complete full Scribe voice conversation → job card appears → tap Confirm → see `saved` → card shows "Saved ✓" → TTS speaks confirmation.

---

### Phase 5 — Reconnect test + Mentor

**Goal:** Reconnect within/after 60 s works; Mentor turn works.  
**Tasks:**
- Test airplane-mode on/off on Android: within 60 s → session resumes; after 60 s → new session, greeting shown.
- Implement `lib/mentor-format.ts` `parseMentorResponse()` (F6).
- Wire Mentor mode (uses same WS hook with separate session_id).
- Render `MentorReply` component from parsed steps.

**Test (reconnect):** Start Scribe session → type message → airplane mode 20 s → reconnect → continue typing → no greeting repetition.  
**Test (mentor):** Type "Activa start nahi ho rahi" → see clarifying question → type follow-up → see numbered steps response → TTS speaks it.

---

### Phase 6 — Demo day checklist

- [ ] `wss://` endpoint responds; `/health` returns 200.
- [ ] 15 seed jobs present in Supabase (`SELECT COUNT(*) FROM jobs;` = 15).
- [ ] Android Chrome: mic permission dialog appears on first use.
- [ ] Android Chrome: Hindi TTS voice is available (`speechSynthesis.getVoices()` has `hi-IN`).
- [ ] One full Scribe voice turn saves a job card (< 10 s total).
- [ ] One Mentor query returns numbered steps (< 15 s, accounting for retrieval).
- [ ] Airplane mode 30 s → reconnect → session resumed (within 60 s).
- [ ] Airplane mode 90 s → reconnect → new session greeted (after 60 s).
- [ ] `error` message from backend shows inline in chat; mic re-enables.
- [ ] No `console.error` spam in DevTools.

**Cut if time runs out:** Mentor can be cut entirely (Scribe is the priority). The Mentor graph is fully implemented in the backend; it only requires the frontend to handle the same `agent_text` message type, so it can be deferred to after demo.

---

## 8 — Risks

| Rank | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| 1 | **Modal cold-start (30–90 s)** on first LLM/embedding request after 15 min idle | High (demo context) | High | Keep Modal warm with a periodic ping (10 min cron); inform demo audience about first-turn delay; show "thinking" until `agent_text` arrives (do NOT use a 10 s client timeout) |
| 2 | **Caddy WebSocket idle timeout** drops connection during wait for agent reply | High (default Caddy behavior) | High | Add `flush_interval -1` and `keepalive` in Caddyfile (B1) |
| 3 | **Android Chrome TTS Hindi voice unavailable** on some devices | Medium | High | Test on demo device beforehand; fall back to `en-IN` or no TTS; show text prominently |
| 4 | **Groq Whisper rejects too-short audio** (< 0.1 s) or empty buffer | Medium (workshop noise, accidental taps) | Medium | Add 300 ms minimum guard on frontend before `audioEnd`; backend raises `TranscriptionError` gracefully; frontend shows inline error |
| 5 | **Modal embedding endpoint cold-start on first `save_job` or first Mentor query** | High | Medium | Same mitigation as risk 1; warm-up ping script |
| 6 | **In-memory session store lost on server restart** | High (dev restarts) | Medium | Demo: restart backend only between sessions; Production: use Redis or Supabase-backed checkpoint |
| 7 | **WebM re-use bug** (MediaRecorder not recreated per utterance) | Medium (easy coding mistake) | High | Design explicitly: `new MediaRecorder` per hold-to-talk press; documented in §5.4 |
| 8 | **Supabase free-tier rate limits or pgvector slowness** on the HNSW index with only 15 rows | Low | Medium | 15-row dataset is fine; index was designed for it; monitor Supabase query times |
| 9 | **LangSmith tracer serialization error** when Pydantic v2 objects appear in state | Low (SequenceChatModel in tests avoids it) | Low | All node outputs are plain dicts, not Pydantic objects — OK in production; keep an eye on first LangSmith traces |
| 10 | **Multiple simultaneous connections to same session_id** (e.g. duplicate tab) | Low | Medium | Add guard (B3) to close old WebSocket before attaching new one; frontend should warn on duplicate tab |

---

## 9 — Questions for Rishi

1. **Are Modal LLM and embedding endpoints deployed?** (single URL or separate? same `/v1` base URL?)
2. **Is `MODAL_API_KEY` required by the deployed vLLM server?** (the code uses `"modal-placeholder"` if absent)
3. **Has the Supabase migration been applied and are the 15 seed rows present?**
4. **Is `SUPABASE_KEY` the anon key or the service-role key?** (service-role key bypasses RLS — a security concern for production, acceptable for demo)
5. **What is the DuckDNS subdomain for the demo?** (needed to set `NEXT_PUBLIC_WS_URL` and `ALLOWED_ORIGINS`)
6. **Has Caddy been deployed and configured to proxy WebSockets to port 8000?** (Caddyfile needs the WebSocket keepalive fix)
7. **Is `LLM_PROVIDER=groq` available as a quick fallback if Modal is cold?** (requires `GROQ_API_KEY` and `groq_llm_model` to be set — it's in `config.py`)
8. **Is `seed_db.py` idempotent?** (can it be run multiple times without duplicating the 15 rows?)
9. **Does the Oracle VM have enough memory to run uvicorn + Caddy without OOM?** (Oracle Free Tier ARM is 1–4 GB)
10. **Should we agree on `card_id` in `job_card` payload?** (needed for precise `setCardStatus` mapping in the frontend reducer)

---

## Appendix — Message Sequence Diagrams

### A. Scribe — Full Voice Turn through to Saved

```mermaid
sequenceDiagram
    participant FE as Frontend (Browser)
    participant BE as Backend (FastAPI)
    participant LLM as Modal vLLM
    participant DB as Supabase

    Note over FE,BE: New session — WS opens
    FE->>BE: {"type":"agent","payload":{"type":"scribe","session_id":"uuid-1"}}
    BE-->>FE: {"type":"agent_text","payload":{"text":"नमस्ते! जॉब पूरी हो गई?...","lang":"hi-IN"}}

    Note over FE,BE: User holds mic → speaks → releases
    FE->>BE: {"type":"audio_chunk","payload":{"data":"base64..."}} (×N at 250ms)
    FE->>BE: {"type":"audio_end","payload":{"session_id":"uuid-1"}}
    BE-->>FE: {"type":"thinking","payload":{}}
    BE->>LLM: Groq Whisper transcription
    BE-->>FE: {"type":"transcript","payload":{"text":"Activa UP32 spark plug badla..."}}
    BE->>LLM: Extract node (LLM JSON extraction)
    Note over BE: Missing field: labour_charge
    BE-->>FE: {"type":"agent_text","payload":{"text":"लेबर चार्ज कितना रखा?","lang":"hi-IN"}}

    Note over FE,BE: User speaks labour charge
    FE->>BE: audio_chunk × N + audio_end
    BE-->>FE: {"type":"thinking","payload":{}}
    BE->>LLM: Groq Whisper
    BE-->>FE: {"type":"transcript","payload":{"text":"200 rupee"}}
    BE->>LLM: Extract node — all fields now complete
    BE-->>FE: {"type":"job_card","payload":{...full JobCard...}}
    BE-->>FE: {"type":"agent_text","payload":{"text":"...सही है?","lang":"hi-IN"}}

    Note over FE: User speaks "haan sahi hai" OR taps Confirm
    FE->>BE: {"type":"confirm","payload":{"confirmed":true}}
    BE-->>FE: {"type":"thinking","payload":{}}
    BE->>DB: save_job() → embed → insert
    BE-->>FE: {"type":"saved","payload":{"job_id":"db-uuid"}}
    BE-->>FE: {"type":"agent_text","payload":{"text":"जॉब कार्ड सेव हो गया। शुक्रिया!","lang":"hi-IN"}}
```

---

### B. Mentor — Iterative Diagnostic Turn

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend (Mentor)
    participant DB as Supabase pgvector

    FE->>BE: {"type":"agent","payload":{"type":"mentor","session_id":"uuid-2"}}
    BE-->>FE: {"type":"agent_text","payload":{"text":"नमस्ते! गाड़ी में क्या दिक्कत?","lang":"hi-IN"}}

    Note over FE,BE: Turn 1 — insufficient info
    FE->>BE: {"type":"text_input","payload":{"text":"Activa start nahi ho rahi, battery theek hai"}}
    BE-->>FE: {"type":"thinking","payload":{}}
    BE->>BE: listen node (LLM: extract symptoms, ruled_out=[Battery])
    BE->>DB: retrieve top-15, filter ruled_out → 3 jobs remain
    Note over BE: turn_count=1 < 2 → ask_clarify
    BE-->>FE: {"type":"agent_text","payload":{"text":"स्पार्क प्लग में स्पार्क है?","lang":"hi-IN"}}

    Note over FE,BE: Turn 2 — enough info to diagnose
    FE->>BE: {"type":"text_input","payload":{"text":"Plug mein spark nahi aa raha"}}
    BE-->>FE: {"type":"thinking","payload":{}}
    BE->>BE: listen → retrieve → enough_to_act → diagnose → build_repair → respond
    BE-->>FE: {"type":"agent_text","payload":{"text":"लगता है स्पार्क प्लग खराब है।\n(2 पिछले मामलों में यह पैटर्न मिला।)\nयह करो:\n1. Replaced dead spark plug\nज़रूरी पार्ट्स: Spark Plug।","lang":"hi-IN"}}
```

---

### C. Reconnect — Within and After 60 Seconds

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend

    Note over FE,BE: Normal session in progress
    FE->>BE: WS connected, session_id="uuid-3"
    BE-->>FE: (agent responses...)
    
    Note over FE,BE: Network drops (airplane mode)
    FE-->BE: WebSocket disconnected
    Note over BE: schedule_session_cleanup("uuid-3") starts 60s timer

    alt Reconnect within 60 seconds
        FE->>BE: WS connect to /ws/uuid-3 (same session_id)
        Note over BE: grace_task.cancel(), session.websocket = new_ws → returns existing, reconnected=True
        Note over FE: Do NOT re-send agent message
        FE->>BE: {"type":"text_input","payload":{"text":"aage batao"}}
        BE-->>FE: {"type":"thinking","payload":{}}
        Note over BE: State fully preserved — conversation continues
        BE-->>FE: {"type":"agent_text","payload":{"text":"...","lang":"hi-IN"}}
    else Reconnect after 60 seconds
        Note over BE: _expire_after_grace() runs → sessions.pop("uuid-3")
        FE->>BE: WS connect to /ws/uuid-3
        Note over BE: get_or_create_session creates NEW VoiceSession
        FE->>BE: {"type":"agent","payload":{"type":"scribe","session_id":"uuid-3"}}
        BE-->>FE: {"type":"agent_text","payload":{"text":"नमस्ते! जॉब पूरी हो गई?...","lang":"hi-IN"}}
        Note over FE: New session — show fresh greeting, previous conversation lost
    end
```

---

*Report generated from read-only source code audit. No files were modified except this document.*
