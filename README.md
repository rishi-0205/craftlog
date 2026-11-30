# Craftlog

Voice-first job logging and diagnostic assistant for two-wheeler workshops in India.

Two-wheeler mechanics rarely have clean hands or time to type job cards or search service manuals. Craftlog solves this over voice (Hindi & Hinglish) using two LangGraph agents backed by a persistent WebSocket (`WS /ws/{session_id}`):

- **Scribe:** Converts spoken job updates into a structured `JobCard` (vehicle, symptom, diagnosis, actions, parts, labour & total), confirms via voice (`"haan"` / `"nahi"`) or UI, and saves embeddings to Supabase `pgvector`.
- **Mentor:** Diagnoses issues grounded strictly in past workshop repairs stored in Supabase, asks clarifying Hindi questions, and surfaces step-by-step repair instructions.

**Stack:** Next.js 15 • FastAPI + LangGraph • Sarvam STT (`saaras:v4`, or Groq Whisper) • Modal vLLM (`sarvamai/sarvam-30b-fp8` + `Alibaba-NLP/gte-Qwen2-1.5B-instruct`) • Supabase `pgvector` • Caddy

---

## 1. Run with Docker (Quickest — Localhost)

Docker Compose starts the **frontend**, **backend**, and **Caddy** together behind one same-origin URL (`localhost`).

### Prerequisites
- Docker Desktop (with Docker Compose v2)
- Modal + Supabase + Sarvam/Groq keys configured in `backend/.env`

### Steps

1. **Set up environment files:**
   ```bash
   cp backend/.env.example backend/.env
   # Edit backend/.env with your Modal, Supabase, and Sarvam/Groq keys

   cp .env.example .env
   # Default: SITE_ADDRESS=localhost (self-signed HTTPS on port 443)
   ```

2. **Start all containers:**
   ```bash
   docker compose up --build
   ```
   *(After the first build, `docker compose up` is enough.)*

3. **Open in your browser:**
   - Go to **`https://localhost`** (or `http://localhost`, which redirects to HTTPS through Caddy).
   - Because Caddy serves `localhost` with a local **self-signed certificate** (so HTTPS/WSS and browser microphone permissions work locally), your browser will show a **"Your connection is not private" / "Not Secure"** warning.
   - Click **Advanced → Proceed to localhost (unsafe)** to open the app.
   - *(Alternative: set `SITE_ADDRESS=http://localhost` in root `.env` for plain HTTP without the certificate prompt—browsers also allow mic access on `http://localhost`.)*

4. **Stop containers:**
   ```bash
   docker compose down
   ```

---

## 2. Run Without Docker (Backend + Frontend Manually)

### Step A — Database & Modal Setup (First-Time Only)

1. **Supabase:** Open the Supabase SQL Editor and run [`backend/app/db/migrations/001_initial.sql`](backend/app/db/migrations/001_initial.sql).
2. **Modal (if deploying your own endpoints):**
   ```bash
   pip install modal
   modal token set --token-id $MODAL_TOKEN_ID --token-secret $MODAL_TOKEN_SECRET
   modal deploy backend/modal/llm_server.py
   modal deploy backend/modal/embed_server.py
   ```
   Add the resulting `.modal.run` URLs to `MODAL_LLM_ENDPOINT` and `MODAL_EMBEDDING_ENDPOINT` in `backend/.env`.

### Step B — Start the Backend (`http://localhost:8000`)

```bash
cd backend
python -m venv venv

# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # Fill in your API keys and endpoints

# Optional: seed 15 sample Hinglish repair jobs into Supabase
python scripts/seed_db.py

uvicorn app.main:app --reload --port 8000
```
> Keep Uvicorn at **1 worker** (`--workers 1` / default)—active WebSocket sessions and LangGraph `MemorySaver` checkpoints live in process memory.

Verify backend health: `GET http://localhost:8000/health` → `{"status": "ok"}`.

### Step C — Start the Frontend (`http://localhost:3000`)

In a second terminal:

```bash
cd frontend
npm install
cp .env.local.example .env.local   # Sets NEXT_PUBLIC_WS_URL=ws://localhost:8000
npm run dev
```

Open **`http://localhost:3000`**.

---

## Reference

### Project Structure

```text
craftlog/
├── docker-compose.yml              # Runs caddy, frontend, and backend on craftlog network
├── Caddyfile                       # Same-origin proxy (/ws/*, /health, /warmup -> backend; else frontend)
├── .env.example                    # SITE_ADDRESS, HTTP_PORT, HTTPS_PORT for Compose/Caddy
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app, lifespan checks, CORS, /health, /warmup
│   │   ├── config.py               # pydantic-settings configuration
│   │   ├── dependencies.py         # LLM/Embedding clients, strict JSON retry & exceptions
│   │   ├── warmup.py               # Single-flight /warmup coordinator for Modal servers
│   │   ├── voice/                  # STT (Sarvam/Groq), session grace period, WS router
│   │   ├── agents/                 # Scribe & Mentor LangGraph agents
│   │   ├── knowledge/              # Embeddings, pgvector retrieval & job store
│   │   └── db/                     # Async Supabase client & 001_initial.sql
│   ├── modal/                      # Modal vLLM LLM (sarvam-30b-fp8) & embedding servers
│   ├── scripts/seed_db.py          # Seeds sample Hinglish jobs with embeddings
│   ├── tests/                      # Unit, graph & live E2E tests
│   ├── Caddyfile.example           # Reverse-proxy template for standalone EC2 + Vercel CORS setup
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── app/                        # Next.js 15 App Router pages
    ├── components/                 # Voice dock, job card, conversation UI
    ├── lib/                        # WebSocket client, runtime getWsUrl(), warmup hooks
    ├── scripts/                    # CLI WebSocket smoke test
    ├── Dockerfile
    ├── package.json
    └── .env.local.example
```

### Key Environment Variables (`backend/.env`)

| Variable | Description |
|---|---|
| `ENVIRONMENT` | `development` or `production` |
| `STT_PROVIDER` | `sarvam` (`backend/.env.example`) or `groq` (code fallback) |
| `SARVAM_API_KEY` / `GROQ_API_KEY` | API key for configured STT (and optional `LLM_PROVIDER=groq`) |
| `LLM_PROVIDER` | `modal` (default) or `groq` |
| `LLM_MODEL` | OpenAI-compatible model ID (`sarvamai/sarvam-30b-fp8`) |
| `GROQ_LLM_MODEL` | Groq fallback model (`llama-3.3-70b-versatile`) |
| `MODAL_LLM_ENDPOINT` / `MODAL_EMBEDDING_ENDPOINT` | Deployed Modal server base URLs |
| `SUPABASE_URL` / `SUPABASE_KEY` | Supabase project URL and secret/anon key |
| `EMBEDDING_MODEL` / `EMBEDDING_DIM` | `Alibaba-NLP/gte-Qwen2-1.5B-instruct` (`1536`) |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins (e.g. `http://localhost:3000,https://the-craftlog.vercel.app`) |
| `LANGSMITH_API_KEY` / `LANGSMITH_PROJECT` | Optional LangSmith tracing |

### Tests & Checks

```bash
# Backend offline unit & integration suite
cd backend && pytest -k "not live" -v

# Backend live E2E suite (Modal + Supabase)
cd backend && pytest tests/test_live_e2e.py -m live -s

# Frontend lint, typecheck & production build
cd frontend && npm run lint && npm run typecheck && npm run build
```

### API & WebSocket Endpoints

- `GET /health` — returns `{"status": "ok"}`.
- `POST /warmup` (`202`, or `?wait=true`) & `GET /warmup` — single-flight warmup for Modal LLM and embedding servers.
- `WS /ws/{session_id}` — JSON messages (`agent`, `audio_chunk`, `audio_end`, `text_input`, `confirm` → `thinking`, `transcript`, `agent_text`, `job_card`, `saved`, `error`) with a 60-second reconnect grace period.
