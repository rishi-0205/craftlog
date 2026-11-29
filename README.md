# Craftlog

Voice-first job documentation and diagnostic experience engine for two-wheeler service centers in India.

Craftlog has two conversational LangGraph agents running over a persistent FastAPI WebSocket (`WS /ws/{session_id}`):
- **Scribe**: Guides technicians via voice/text to log completed service jobs into a structured `JobCard`, confirms details (via UI button or spoken `"haan"`/`"nahi"`), embeds, and saves to Supabase `pgvector`.
- **Mentor**: Helps technicians diagnose vehicle problems grounded strictly in past knowledge-base jobs, asks clarifying questions when needed, extracts ordered repair steps, and iteratively suggests alternative grounded diagnoses if an initial suggestion fails.

---

## Folder Structure

```text
craftlog/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app, lifespan checks, CORS, routes
│   │   ├── config.py                # pydantic-settings configuration
│   │   ├── dependencies.py          # Typed exceptions & LLM/Embedding clients
│   │   ├── voice/
│   │   │   ├── stt.py               # Modular STT (Groq Whisper default + Sarvam adapter)
│   │   │   ├── session.py           # VoiceSession registry + 60s reconnect grace period
│   │   │   └── router.py            # WS /ws/{session_id} router
│   │   ├── agents/
│   │   │   ├── scribe/              # Scribe LangGraph (state, prompts, nodes, graph)
│   │   │   └── mentor/              # Mentor LangGraph (state, prompts, nodes, graph)
│   │   ├── knowledge/
│   │   │   ├── embeddings.py        # OpenAI-compatible Modal embeddings
│   │   │   ├── retrieval.py         # Supabase match_jobs pgvector cosine search
│   │   │   └── store.py             # Save/read JobCard records
│   │   ├── db/
│   │   │   ├── client.py            # Async Supabase client singleton
│   │   │   ├── models.py            # Raw DB row model
│   │   │   └── migrations/
│   │   │       └── 001_initial.sql  # jobs table, HNSW index, match_jobs RPC
│   │   ├── schemas/                 # job.py, search.py, ws.py
│   │   └── utils/parts_dict.py      # Canonical two-wheeler parts & normalizer
│   ├── modal/
│   │   ├── llm_server.py            # Modal vLLM OpenAI-compatible chat server
│   │   └── embed_server.py          # Modal vLLM OpenAI-compatible 1536-dim embed server
│   ├── scripts/seed_db.py           # Seeds 15 Hinglish jobs with embeddings
│   ├── tests/                       # Unit, graph, STT, retrieval & integration tests
│   ├── Caddyfile.example            # TLS/WSS reverse proxy template for Oracle VM
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
└── frontend/                        # Owned separately by frontend developer
```

---

## Local Setup

### 1. Python Environment & Dependencies

```bash
cd backend
python -m venv venv

# Linux / macOS:
source venv/bin/activate
# Windows PowerShell:
.\venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
```

### 2. Environment Variables (`backend/.env`)

| Variable | Description |
|---|---|
| `ENVIRONMENT` | `development` or `production` |
| `STT_PROVIDER` | `groq` (default) or `sarvam` |
| `GROQ_API_KEY` | Groq API key for `whisper-large-v3-turbo` (and optional `LLM_PROVIDER=groq`) |
| `SARVAM_API_KEY` | Optional Sarvam AI key for `saaras:v4` STT |
| `LLM_PROVIDER` | `modal` (default) or `groq` |
| `LLM_MODEL` | OpenAI-compatible model ID (default: `Qwen/Qwen2.5-7B-Instruct`) |
| `GROQ_LLM_MODEL` | Fallback Groq model when `LLM_PROVIDER=groq` |
| `MODAL_TOKEN_ID` / `MODAL_TOKEN_SECRET` | Modal CLI deployment tokens |
| `MODAL_LLM_ENDPOINT` | Deployed Modal LLM `/v1` base URL |
| `MODAL_EMBEDDING_ENDPOINT` | Deployed Modal embedding `/v1` base URL |
| `MODAL_API_KEY` | Optional bearer key if configured on Modal `--api-key` |
| `SUPABASE_URL` / `SUPABASE_KEY` | Supabase project URL and service/anon key |
| `EMBEDDING_MODEL` | `Alibaba-NLP/gte-Qwen2-1.5B-instruct` |
| `EMBEDDING_DIM` | `1536` (must match `001_initial.sql`) |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins (e.g. `http://localhost:3000,https://your-app.vercel.app`) |
| `LANGSMITH_API_KEY` / `LANGSMITH_PROJECT` / `LANGCHAIN_TRACING_V2` | LangSmith tracing config |

### 3. Deploy Modal Inference Servers (OpenAI-Compatible)

```bash
pip install modal
modal token set --token-id $MODAL_TOKEN_ID --token-secret $MODAL_TOKEN_SECRET

modal deploy backend/modal/llm_server.py
modal deploy backend/modal/embed_server.py
```

Copy the two resulting `.modal.run` URLs (appending `/v1`, e.g., `https://<workspace>--craftlog-llm-server-serve.modal.run/v1`) into `MODAL_LLM_ENDPOINT` and `MODAL_EMBEDDING_ENDPOINT` in `backend/.env`.

### 4. Supabase Migration & Seed Data

1. Open the **Supabase SQL Editor** and execute [`backend/app/db/migrations/001_initial.sql`](backend/app/db/migrations/001_initial.sql).
2. Run the idempotent seed script (embeds and inserts all 15 sample jobs):

```bash
cd backend
python scripts/seed_db.py
```

### 5. Run Server & Automated Tests

```bash
cd backend
uvicorn app.main:app --reload --port 8000
# Health check: GET http://localhost:8000/health -> {"status": "ok"}

pytest -v
```

---

## Oracle Cloud + Caddy (`wss://`) Deployment Notes

Because an HTTPS frontend (e.g. Vercel) cannot open insecure `ws://` connections to a raw IP address (and Android Chrome requires HTTPS for microphone permissions):
1. Point a free DuckDNS domain (e.g., `craftlog-api.duckdns.org`) to your Oracle VM public IP.
2. Open TCP ports `80` and `443` in Oracle Cloud VCN Security Lists and the VM OS firewall.
3. Run the FastAPI container (`docker build -t craftlog-backend ./backend && docker run -d -p 8000:8000 --env-file backend/.env craftlog-backend`) behind Caddy using `backend/Caddyfile.example`.
4. Set `ALLOWED_ORIGINS=http://localhost:3000,https://<your-frontend>.vercel.app` in `backend/.env` and `NEXT_PUBLIC_WS_URL=wss://craftlog-api.duckdns.org` in frontend env.

---

## WebSocket Protocol Reference (`WS /ws/{session_id}`)

Every message is JSON: `{"type": "<type>", "payload": <object>}`.
Sessions remain active for a **60-second grace period** after disconnect—reconnecting with the same `session_id` resumes state seamlessly.

### Frontend -> Backend
- `agent`: `{"type": "scribe" | "mentor", "session_id": "..."}` — selects active agent and triggers Devanagari greeting.
- `audio_chunk`: `{"data": "<base64 audio/webm;codecs=opus>", "session_id": "..."}` — buffers chunk until `audio_end`.
- `audio_end`: `{"session_id": "..."}` — triggers `thinking` -> STT -> `transcript` -> active agent turn.
- `text_input`: `{"text": "...", "session_id": "..."}` — typed fallback; emits `thinking` -> runs agent directly (**no `transcript` echo**).
- `confirm`: `{"confirmed": true | false, "session_id"?: "..."}` — confirms or rejects Scribe job card (spoken `"haan"` / `"nahi"` via voice/`text_input` also works).

### Backend -> Frontend
- `thinking`: `{}` — show loading indicator until `agent_text` arrives.
- `transcript`: `{"text": "..."}` — sent after `audio_end` transcription completes.
- `agent_text`: `{"text": "...", "lang": "hi-IN" | "en-IN"}` — Devanagari Hindi for `hi-IN` so `window.speechSynthesis` pronounces naturally. Mentor responses follow:
  ```text
  <diagnosis>
  (<N> पिछले मामलों में यह पैटर्न मिला।)
  यह करो:
  1. <step 1>
  2. <step 2>
  ज़रूरी पार्ट्स: <parts list>।
  ```
- `job_card`: `JobCard` dict (Scribe confirm step; `parts[].price` and `total_amount` are optional nullable fields).
- `saved`: `{"job_id": "<uuid>"}` — emitted after Scribe persists the confirmed job.
- `error`: `{"message": "..."}` — non-fatal error; WebSocket stays open.
