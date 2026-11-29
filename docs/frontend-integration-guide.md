# Craftlog — Frontend Integration Guide

> **Audience**: Frontend Developer (Next.js / TypeScript, mobile-first for Android Chrome)  
> **Scope**: Everything needed to integrate with the Craftlog FastAPI + LangGraph backend (`backend/`).

---

## 1. Endpoints & Environment Variables

### Environment Variable (Frontend)
Only **one** environment variable is needed on the frontend (`.env.local` for local dev, Vercel Environment Variables for demo/prod):

```bash
# Local development
NEXT_PUBLIC_WS_URL=ws://localhost:8000

# Deployed demo (Vercel HTTPS -> Oracle Cloud + Caddy TLS)
# NEXT_PUBLIC_WS_URL=wss://<your-subdomain>.duckdns.org
```

> **Important (Mixed Content & Mic Permissions):**  
> Android Chrome **blocks** `MediaRecorder` microphone access on plain `http://` (except `localhost`), and **blocks** `ws://` connections from an `https://` Vercel page. Always use `wss://` when the frontend is served over `https://`.

### Backend Routes
| Route | Method | Purpose |
|---|---|---|
| `/health` | `GET` | Liveness check; returns `{"status": "ok"}`. |
| `/ws/{session_id}` | `WS` | Persistent bidirectional JSON WebSocket for Scribe or Mentor. |

---

## 2. Session Lifecycle & Reconnection (60s Grace Period)

1. **Generate `session_id`**: Create a UUID v4 on page/flow start (`crypto.randomUUID()`) and store it in `sessionStorage` so it survives a page refresh within the same tab.
2. **Start fresh**: When the user starts a **new job** (Scribe) or taps **"New question"** (Mentor), generate a **new** `session_id` and open a new WebSocket connection.
3. **Select agent immediately on first connect**:
   As soon as `ws.onopen` fires for a **new** session, send the `"agent"` message (`"scribe"` or `"mentor"`) before any audio or text. The backend immediately responds with `"agent_text"` containing the opening Devanagari Hindi greeting.
4. **Reconnect within 60 seconds**:
   If the WebSocket drops unexpectedly, reconnect to `/ws/{session_id}` using the **exact same `session_id`** (recommended: 2s delay, exponential backoff up to 5 retries).
   - The backend preserves the `VoiceSession` and LangGraph `MemorySaver` conversation state for **60 seconds** after disconnect.
   - **Do NOT re-send `"agent"` on reconnect**—re-sending `"agent"` re-triggers the `greet` node. Simply resume sending `"audio_chunk"` / `"text_input"` / `"confirm"` on the restored socket.

---

## 3. TypeScript Contracts (`schemas/ws.py` & `schemas/job.py`)

Copy these interfaces directly into your frontend `lib/types.ts`:

```ts
export type AgentType = "scribe" | "mentor";
export type ActionType = "change" | "fix" | "clean";
export type PartUnit = "piece" | "ml" | "litre" | "set";

export interface ActionItem {
  type: ActionType;
  description: string;
}

export interface PartItem {
  name: string;               // Always canonical English (e.g. "Spark Plug")
  quantity: number;
  unit: PartUnit;
  price: number | null;       // Optional unit price in INR
}

export interface JobCard {
  vehicle_number: string | null;
  vehicle_model: string | null;
  symptom: string | null;
  diagnosis: string | null;
  actions: ActionItem[];
  parts: PartItem[];
  labour_charge: number | null;
  total_amount: number | null; // Optional total in INR (auto-computed if all prices + labour known)
}

// ---------- Frontend -> Backend ----------
export type ClientWSMessage =
  | { type: "agent"; payload: { type: AgentType; session_id?: string } }
  | { type: "audio_chunk"; payload: { data: string; session_id?: string } }
  | { type: "audio_end"; payload: { session_id?: string } }
  | { type: "text_input"; payload: { text: string; session_id?: string } }
  | { type: "confirm"; payload: { confirmed: boolean; session_id?: string } };

// ---------- Backend -> Frontend ----------
export type ServerWSMessage =
  | { type: "thinking"; payload: Record<string, never> }
  | { type: "transcript"; payload: { text: string } }
  | { type: "agent_text"; payload: { text: string; lang: "hi-IN" | "en-IN" | string } }
  | { type: "job_card"; payload: JobCard }
  | { type: "saved"; payload: { job_id: string } }
  | { type: "error"; payload: { message: string } };
```

---

## 4. Message-by-Message Behavior

### Frontend -> Backend

| `type` | When to Send | Notes |
|---|---|---|
| `agent` | Immediately after `onopen` on a new session | Required before any `audio_end`, `text_input`, or `confirm`. |
| `audio_chunk` | Every `250ms` while recording | `data` is base64 of the `Blob` chunk from `MediaRecorder` (`audio/webm;codecs=opus`). Backend buffers chunks in memory until `audio_end`. |
| `audio_end` | On 1.5s silence **or** mic release | Triggers `thinking` -> STT -> `transcript` -> active agent turn. |
| `text_input` | When user submits typed fallback | Backend emits `thinking` and **skips STT**. **No `transcript` message is echoed back**—render the user's bubble immediately when sending. |
| `confirm` | When user taps Confirm (`true`) or Reject (`false`) on Scribe `job_card` | Only valid in Scribe mode. Spoken `"haan"` / `"nahi"` via voice or `text_input` also works identically. |

### Backend -> Frontend

| `type` | When Backend Sends It | What Frontend Should Do |
|---|---|---|
| `thinking` | Immediately after `audio_end`, `text_input`, or `confirm` | Show loading indicator and disable duplicate send until `agent_text` or `error` arrives. |
| `transcript` | After `audio_end` transcription completes | Append as the **user's** message bubble in `ConversationHistory`. |
| `agent_text` | After agent finishes processing (or on `"agent"` greeting) | Stop loading indicator, append as **agent's** bubble, and speak `payload.text` using `window.speechSynthesis` with `utterance.lang = payload.lang` (`"hi-IN"`). Hindi replies are in **Devanagari** so Android TTS pronounces them cleanly. |
| `job_card` | Scribe only, right before `"सही है?"` `agent_text` at the confirm step | Render structured `JobCard` inline in chat and reveal Confirm / Reject (`"Nahi, theek karo"`) buttons. Handle `null` `price` / `total_amount` gracefully. |
| `saved` | Scribe only, right before `"जॉब कार्ड सेव हो गया। शुक्रिया!"` `agent_text` | Show saved confirmation state, **hide/disable Confirm & Reject buttons** (even if triggered by spoken `"haan"` rather than button tap), and disable further mic input for that job. |
| `error` | On STT, LLM JSON, retrieval, DB, or payload validation error | Stop loading indicator and display `payload.message`. **The WebSocket remains open**—user can retry immediately. |

---

## 5. Agent Conversation Flows

### A. Scribe (Job Logging Agent)

```mermaid
sequenceDiagram
    participant U as Technician (UI)
    participant B as Backend (Scribe)

    U->>B: {"type": "agent", "payload": {"type": "scribe", "session_id"}}
    B-->>U: agent_text ("नमस्ते! जॉब पूरी हो गई? बताओ क्या हुआ था गाड़ी में।", lang: "hi-IN")

    U->>B: audio_chunk... + audio_end (or text_input)
    B-->>U: thinking
    B-->>U: transcript (only if audio_end)

    alt Missing required fields
        B-->>U: agent_text (single Devanagari follow-up question, e.g. "लेबर चार्ज कितना रखा?")
        Note over U,B: Repeats until vehicle_number, vehicle_model, symptom, diagnosis, actions, parts (or explicit none), and labour_charge are filled
    end

    B-->>U: job_card (complete JobCard JSON, optional part prices & total_amount)
    B-->>U: agent_text (Devanagari summary ending with "सही है?")

    alt Confirmed via Button OR Spoken "haan" / "sahi hai"
        U->>B: confirm(true) OR audio_end("haan sahi hai")
        B-->>U: thinking
        B-->>U: saved ({ job_id })
        B-->>U: agent_text ("जॉब कार्ड सेव हो गया। शुक्रिया!")
    else Rejected via Button OR Spoken "nahi"
        U->>B: confirm(false) OR audio_end("nahi")
        B-->>U: thinking
        B-->>U: agent_text ("ठीक है, क्या बदलना है बताओ।")
        Note over U,B: Next user turn updates/overwrites corrected fields and re-emits updated job_card
    end
```

**Scribe UI Notes:**
- Always expect `job_card` to arrive **immediately before** `agent_text` (`"सही है?"`) during the confirm step.
- If the technician rejects (`confirm: false` or `"nahi"`) and provides a correction, a **new updated `job_card`** + `"सही है?"` `agent_text` will be emitted once extracted.
- If the technician confirms by voice (`"haan"`), `saved` arrives without any `confirm` button click—always react to `saved` to lock the Confirm/Reject UI.

---

### B. Mentor (Iterative Diagnostic & Repair Agent)

```mermaid
sequenceDiagram
    participant U as Technician (UI)
    participant B as Backend (Mentor)

    U->>B: {"type": "agent", "payload": {"type": "mentor", "session_id"}}
    B-->>U: agent_text ("नमस्ते! गाड़ी में क्या दिक्कत आ रही है? बताओ।", lang: "hi-IN")

    U->>B: audio_end / text_input ("Activa start nahi ho rahi, battery theek hai")
    B-->>U: thinking
    B-->>U: transcript (if audio_end)
    B-->>U: agent_text (1 short Devanagari clarifying question ending with "?")

    U->>B: audio_end / text_input ("Kick bhi nahi lag rahi, plug mein spark nahi hai")
    B-->>U: thinking
    B-->>U: transcript (if audio_end)
    B-->>U: agent_text (Diagnosis + "(N पिछले मामलों में यह पैटर्न मिला।)" + "यह करो:\n1. ..." + "ज़रूरी पार्ट्स: ...")

    opt Previous diagnosis didn't fix the bike
        U->>B: audio_end / text_input ("Spark plug badal diya, phir bhi start nahi ho rahi, aur kya ho sakta hai?")
        B-->>U: thinking
        B-->>U: agent_text (Next grounded diagnosis from KB, or fallback if exhausted)
    end
```

#### Parsing Mentor Diagnostic Replies for Structured UI
When Mentor reaches a diagnosis, `agent_text.payload.text` uses this deterministic structure:

```text
लगता है स्पार्क प्लग खराब है, 2 पिछले मामलों में यही मिला था।
(2 पिछले मामलों में यह पैटर्न मिला।)
यह करो:
1. Replaced dead spark plug and checked ignition coil
2. Cleaned ignition cap
ज़रूरी पार्ट्स: Spark Plug।
```

If the knowledge base has no matching / remaining records, Mentor returns:
```text
पर्याप्त डेटा नहीं है, सीनियर मैकेनिक से चेक करवाओ।
```

Helper to parse Mentor's `agent_text` into structured UI sections:

```ts
export interface ParsedMentorDiagnosis {
  isStructured: boolean;
  diagnosis: string;
  caseCountText?: string;
  steps: string[];
  partsLine?: string;
}

export function parseMentorResponse(text: string): ParsedMentorDiagnosis {
  if (!text.includes("यह करो:")) {
    return { isStructured: false, diagnosis: text, steps: [] };
  }

  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const steps: string[] = [];
  let caseCountText: string | undefined;
  let partsLine: string | undefined;
  const diagLines: string[] = [];
  let inSteps = false;

  for (const line of lines) {
    if (line.startsWith("(") && line.includes("पिछले मामलों")) {
      caseCountText = line.replace(/[()]/g, "");
      continue;
    }
    if (line === "यह करो:") {
      inSteps = true;
      continue;
    }
    if (line.startsWith("ज़रूरी पार्ट्स:")) {
      inSteps = false;
      partsLine = line.replace("ज़रूरी पार्ट्स:", "").replace(/।$/, "").trim();
      continue;
    }
    if (inSteps && /^\d+\.\s+/.test(line)) {
      steps.push(line.replace(/^\d+\.\s+/, ""));
    } else if (!inSteps) {
      diagLines.push(line);
    }
  }

  return {
    isStructured: steps.length > 0,
    diagnosis: diagLines.join(" "),
    caseCountText,
    steps,
    partsLine,
  };
}
```

---

## 6. Audio Recording & Browser TTS Implementation Notes

### Safe Base64 Conversion (Avoids Spread Stack Overflow)
Do **not** use `btoa(String.fromCharCode(...new Uint8Array(buffer)))` on large audio blobs—it can throw `RangeError: Maximum call stack size exceeded` if a chunk is large. Use a loop:

```ts
function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}
```

### Recommended `MediaRecorder` Setup
```ts
const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
  ? "audio/webm;codecs=opus"
  : "audio/webm";

const mediaRecorder = new MediaRecorder(stream, { mimeType });
mediaRecorder.ondataavailable = async (event) => {
  if (event.data.size > 0 && ws.readyState === WebSocket.OPEN) {
    const base64 = arrayBufferToBase64(await event.data.arrayBuffer());
    ws.send(JSON.stringify({
      type: "audio_chunk",
      payload: { session_id: sessionId, data: base64 },
    }));
  }
};
mediaRecorder.start(250);
```

### Browser TTS (`window.speechSynthesis`)
- Always stop current speech (`window.speechSynthesis.cancel()`) when:
  1. A new `agent_text` arrives, or
  2. The technician taps the mic button to start speaking.
- Set `utterance.lang = payload.lang` (`"hi-IN"` or `"en-IN"`).
- Note on Modal cold starts: the **first** request after 15 minutes of backend inactivity can take ~30–90 seconds while Modal boots the GPU container; keep the `thinking` indicator visible until `agent_text` or `error` arrives (do not add an aggressive 10s client timeout).

---

## 7. Quick Browser Console Test (Against Local or Deployed Backend)

Open DevTools on `http://localhost:3000` (or any page) and paste:

```js
const sessionId = crypto.randomUUID();
const ws = new WebSocket(`ws://localhost:8000/ws/${sessionId}`);

ws.onmessage = (e) => console.log("<-", JSON.parse(e.data));

ws.onopen = () => {
  ws.send(JSON.stringify({
    type: "agent",
    payload: { session_id: sessionId, type: "scribe" },
  }));

  setTimeout(() => {
    ws.send(JSON.stringify({
      type: "text_input",
      payload: {
        session_id: sessionId,
        text: "Honda Activa 6G UP32AB1234 start nahi ho rahi thi, spark plug 180 ka badla, labour 200",
      },
    }));
  }, 500);
};
```
You should observe:
1. `agent_text` greeting (`"नमस्ते! ..."`, `lang: "hi-IN"`)
2. `thinking` (`{}`)
3. `job_card` (with normalized `"Spark Plug"`, `price: 180`, `labour_charge: 200`, `total_amount: 380`)
4. `agent_text` confirmation summary ending with `"सही है?"`
