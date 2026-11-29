# Craftlog — Agent Prompt for Backend & AI Integration

## What This Document Is

This is the complete implementation brief for the backend and AI layer of Craftlog. It is written for a coding agent. Every architectural decision is already made. Your job is to implement exactly what is described here, in the order described, without deviation unless something is technically impossible.

---

## Product Summary

Craftlog is a voice-first job documentation and experience engine for two-wheeler service centers in India. It has two agents:

- **Scribe**: guides a technician through documenting a completed job via voice conversation, produces a structured job card, saves it to the knowledge base
- **Mentor**: guides a technician or new hire through diagnosing a vehicle issue and understanding the repair, using only past jobs from the knowledge base as its source of truth

Both agents run as voice conversations over a persistent WebSocket connection. The user speaks, Groq transcribes, the agent thinks and responds, the frontend speaks the response back via browser TTS.

---

## Repository Structure

```
craftlog/
├── backend/
│   ├── app/
│   │   ├── main.py                        # FastAPI app, WebSocket routes, CORS
│   │   ├── config.py                      # pydantic-settings config
│   │   ├── dependencies.py                # shared FastAPI deps
│   │   │
│   │   ├── voice/
│   │   │   ├── __init__.py
│   │   │   ├── stt.py                     # Groq Whisper wrapper
│   │   │   ├── session.py                 # WebSocket session lifecycle
│   │   │   └── router.py                  # WebSocket endpoint definitions
│   │   │
│   │   ├── agents/
│   │   │   ├── __init__.py
│   │   │   ├── scribe/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── graph.py               # LangGraph graph definition
│   │   │   │   ├── nodes.py               # all node functions
│   │   │   │   ├── state.py               # ScribeState TypedDict
│   │   │   │   └── prompts.py             # all prompt templates
│   │   │   └── mentor/
│   │   │       ├── __init__.py
│   │   │       ├── graph.py               # LangGraph graph definition
│   │   │       ├── nodes.py               # all node functions
│   │   │       ├── state.py               # MentorState TypedDict
│   │   │       └── prompts.py             # all prompt templates
│   │   │
│   │   ├── knowledge/
│   │   │   ├── __init__.py
│   │   │   ├── embeddings.py              # embed text, batch embed jobs
│   │   │   ├── retrieval.py               # pgvector semantic search
│   │   │   └── store.py                   # save/read job records
│   │   │
│   │   ├── db/
│   │   │   ├── __init__.py
│   │   │   ├── client.py                  # Supabase client singleton
│   │   │   ├── models.py                  # Pydantic models for DB rows
│   │   │   └── migrations/
│   │   │       └── 001_initial.sql        # schema + pgvector index
│   │   │
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── job.py                     # JobCard, Action, Part schemas
│   │   │   ├── ws.py                      # WebSocket message schemas
│   │   │   └── search.py                  # search result schemas
│   │   │
│   │   └── utils/
│   │       ├── __init__.py
│   │       └── parts_dict.py              # colloquial → canonical part names
│   │
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py
│   │   ├── test_stt.py
│   │   ├── test_scribe_graph.py
│   │   ├── test_mentor_graph.py
│   │   ├── test_retrieval.py
│   │   └── fixtures/
│   │       ├── sample_transcripts.py      # 10 Hinglish test narrations
│   │       └── sample_jobs.py             # 15 seeded job records
│   │
│   ├── scripts/
│   │   └── seed_db.py                     # seeds 15 jobs with embeddings
│   │
│   ├── .env.example
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/                              # owned by frontend developer, do not touch
│
├── .gitignore
└── README.md
```

---

## Tech Stack

| Layer | Choice |
|---|---|
| Backend framework | FastAPI (Python 3.11+) |
| WebSocket | FastAPI native WebSocket |
| STT | Groq Whisper API (whisper-large-v3-turbo) |
| LLM inference | Modal (serverless, free dev tier) |
| LLM orchestration | LangChain + LangGraph |
| Monitoring | LangSmith (trace every node of every graph) |
| Database | Supabase free tier (Postgres + pgvector) |
| Embeddings | Groq-hosted or Modal-hosted open model |
| TTS | Browser SpeechSynthesis API (frontend, free) |
| Hosting | Oracle Cloud Free Tier |

---

## Environment Variables

```bash
# .env.example

# Groq
GROQ_API_KEY=

# Modal
MODAL_TOKEN_ID=
MODAL_TOKEN_SECRET=
MODAL_LLM_ENDPOINT=        # deployed Modal function URL

# Supabase
SUPABASE_URL=
SUPABASE_KEY=

# Embeddings
EMBEDDING_MODEL=            # model name used at both save and search time
EMBEDDING_DIM=1536          # must match pgvector column dimension

# LangSmith
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=craftlog-dev
LANGCHAIN_TRACING_V2=true
```

---

## Database Schema

File: `backend/app/db/migrations/001_initial.sql`

```sql
-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Jobs table
CREATE TABLE IF NOT EXISTS jobs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_number  TEXT,
    vehicle_model   TEXT,
    symptom         TEXT NOT NULL,
    diagnosis       TEXT NOT NULL,
    actions         JSONB NOT NULL DEFAULT '[]',
    parts           JSONB NOT NULL DEFAULT '[]',
    labour_charge   NUMERIC,
    raw_transcript  TEXT,
    language        TEXT DEFAULT 'hinglish',
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    embedding       VECTOR(1536)
);

-- Semantic search index
CREATE INDEX IF NOT EXISTS jobs_embedding_idx
    ON jobs USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
```

---

## Pydantic Schemas

### JobCard (`backend/app/schemas/job.py`)

```python
from pydantic import BaseModel, Field
from typing import Literal
from uuid import UUID

class Action(BaseModel):
    type: Literal["change", "fix", "clean"]
    description: str

class Part(BaseModel):
    name: str                    # always canonical after normalization
    quantity: float
    unit: str = "piece"          # piece | ml | litre | set

class JobCard(BaseModel):
    vehicle_number: str | None = None
    vehicle_model: str | None = None
    symptom: str | None = None
    diagnosis: str | None = None
    actions: list[Action] = Field(default_factory=list)
    parts: list[Part] = Field(default_factory=list)
    labour_charge: float | None = None

class SavedJob(JobCard):
    id: UUID
    raw_transcript: str | None
    language: str
    created_at: str
```

### WebSocket Messages (`backend/app/schemas/ws.py`)

All WebSocket messages are JSON. Both directions use this envelope:

```python
from pydantic import BaseModel
from typing import Literal, Any

class WSMessage(BaseModel):
    type: str          # see message types below
    payload: Any

# Frontend → Backend message types:
# "audio_chunk"   payload: { data: base64_audio_bytes, session_id: str }
# "audio_end"     payload: { session_id: str }
# "text_input"    payload: { text: str, session_id: str }   # typed fallback
# "confirm"       payload: { session_id: str, confirmed: bool }
# "agent"         payload: { type: "scribe" | "mentor", session_id: str }

# Backend → Frontend message types:
# "transcript"    payload: { text: str }
# "agent_text"    payload: { text: str }                    # speak this via TTS
# "job_card"      payload: JobCard dict                     # show card UI
# "saved"         payload: { job_id: str }
# "error"         payload: { message: str }
# "thinking"      payload: {}                               # show loading state
```

---

## Layer 1: Shared Voice Pipeline

### STT (`backend/app/voice/stt.py`)

```python
# Responsibilities:
# - Accept raw audio bytes (webm/ogg from MediaRecorder)
# - Send to Groq Whisper API
# - Return transcript string
# - Log latency to LangSmith

async def transcribe(audio_bytes: bytes, language: str = "hi") -> str:
    """
    Send audio_bytes to Groq whisper-large-v3-turbo.
    language: "hi" for Hindi/Hinglish, "en" for English.
    Returns transcript string.
    Raises TranscriptionError on failure.
    """
```

Implementation notes:
- Use `groq` Python SDK
- Model: `whisper-large-v3-turbo`
- Pass `language="hi"` for Hinglish (Whisper handles code-switching well)
- Wrap in try/except, raise a typed `TranscriptionError`
- Log start time and end time, emit to LangSmith as a custom span

### Session Management (`backend/app/voice/session.py`)

```python
# Session holds all state for one WebSocket connection.
# One session = one user = one active agent conversation.

class VoiceSession:
    session_id: str
    agent_type: Literal["scribe", "mentor"]
    websocket: WebSocket
    audio_buffer: bytearray          # accumulates chunks until audio_end
    graph_state: ScribeState | MentorState   # current LangGraph state
    created_at: datetime
```

- Sessions are stored in a module-level dict: `sessions: dict[str, VoiceSession]`
- Session is created on WebSocket connect
- Session is destroyed on WebSocket disconnect or explicit close
- Each session holds its own LangGraph state so conversation memory persists across turns

### WebSocket Router (`backend/app/voice/router.py`)

Single WebSocket endpoint:

```
WS /ws/{session_id}
```

Message handling loop:

```
1. Receive message
2. Parse as WSMessage
3. Route by message.type:
   - "agent"       → set session.agent_type, send greeting
   - "audio_chunk" → append to session.audio_buffer
   - "audio_end"   → transcribe buffer → run agent → send response
   - "text_input"  → skip transcription → run agent directly
   - "confirm"     → run confirm node on active graph
4. On any exception → send "error" message, do not close socket
```

---

## Layer 2: Scribe (Logging Agent)

### Purpose

Guide a technician through documenting a completed job via voice. Ask follow-up questions for any missing fields. Confirm the final job card. Save to database.

### ScribeState (`backend/app/agents/scribe/state.py`)

```python
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages

class ScribeState(TypedDict):
    messages: Annotated[list, add_messages]   # full conversation history
    job_card: dict                             # partial JobCard being built
    missing_fields: list[str]                 # fields not yet filled
    confirmed: bool                            # technician confirmed the card
    turn_count: int                            # number of conversation turns
```

### Scribe Graph Architecture

```
                    ┌─────────────────────────────────────┐
                    │           SCRIBE GRAPH               │
                    └─────────────────────────────────────┘

   START
     │
     ▼
┌─────────┐
│  greet  │  Sends opening message: "Job ka description batao"
└─────────┘
     │
     ▼
┌──────────────┐
│   extract    │  Runs extraction chain on latest transcript.
│              │  Updates job_card with any new fields found.
│              │  Normalizes part names via parts_dict.
│              │  Sets missing_fields list.
└──────────────┘
     │
     ▼
┌──────────────────┐
│  check_complete  │  Router node. No LLM call.
└──────────────────┘
     │
     ├── missing_fields not empty ──► ┌───────────┐
     │                                │  ask_next │  Generates one follow-up
     │                                │           │  question for the first
     │                                └───────────┘  missing field.
     │                                      │
     │                                      ▼
     │                                   (wait for
     │                                  next user turn)
     │                                      │
     │                                      └──────────────► extract (loop)
     │
     └── all fields present ──────► ┌─────────────┐
                                     │   confirm   │  Reads back job card summary.
                                     │             │  Asks "Sahi hai?"
                                     └─────────────┘
                                           │
                             ┌─────────────┴─────────────┐
                        confirmed=true              confirmed=false
                             │                           │
                             ▼                           ▼
                       ┌──────────┐              ┌──────────────┐
                       │   save   │              │  ask_correct │
                       │          │              │              │
                       └──────────┘              └──────────────┘
                             │                           │
                             ▼                           └──► extract (loop)
                            END
```

### Scribe Node Implementations (`backend/app/agents/scribe/nodes.py`)

**greet node**
```python
async def greet(state: ScribeState) -> ScribeState:
    """
    Returns opening message.
    Does not call LLM.
    Message: "Namaste! Job complete ho gayi? Batao kya hua tha vehicle mein."
    Appends AIMessage to state.messages.
    """
```

**extract node**
```python
async def extract(state: ScribeState) -> ScribeState:
    """
    Takes last HumanMessage from state.messages.
    Normalizes part names using parts_dict before sending to LLM.
    Calls extraction chain (LangChain) via Modal.
    Merges returned fields into state.job_card (never overwrites confirmed fields).
    Recomputes state.missing_fields.
    Returns updated state.
    Wrapped in LangSmith trace named "scribe.extract".
    """
```

Required fields for a complete job card:
```python
REQUIRED_FIELDS = [
    "vehicle_number",
    "vehicle_model",
    "symptom",
    "diagnosis",
    "actions",    # list must have at least one item
    "parts",      # list must have at least one item
    "labour_charge"
]
```

**check_complete node (router)**
```python
def check_complete(state: ScribeState) -> Literal["ask_next", "confirm"]:
    """
    Pure function, no LLM call.
    Returns "ask_next" if state.missing_fields is non-empty.
    Returns "confirm" if all required fields are present.
    """
```

**ask_next node**
```python
async def ask_next(state: ScribeState) -> ScribeState:
    """
    Takes first item from state.missing_fields.
    Calls follow-up chain (LangChain) via Modal.
    Returns one short Hinglish question.
    Appends AIMessage to state.messages.
    Wrapped in LangSmith trace named "scribe.ask_next".
    """
```

Follow-up question map (use this, do not ask LLM to invent questions for simple fields):
```python
FOLLOWUP_QUESTIONS = {
    "vehicle_number": "Vehicle ka number kya hai?",
    "vehicle_model":  "Kaunsa model hai? Jaise Activa, Splendor, Pulsar.",
    "symptom":        "Kya problem thi vehicle mein?",
    "diagnosis":      "Problem ki wajah kya nikli?",
    "actions":        "Kya kiya aapne? Koi part badla, saaf kiya, ya fix kiya?",
    "parts":          "Koi parts use kiye? Jaise spark plug, air filter, engine oil?",
    "labour_charge":  "Labour charge kitna rakha?",
}
# Only call LLM if the missing field is not in this map.
```

**confirm node**
```python
async def confirm(state: ScribeState) -> ScribeState:
    """
    Builds a plain-language summary of state.job_card.
    Example: "Theek hai. Honda Activa 6G, UP32AB1234.
              Problem: start nahi ho raha tha.
              Kiya: spark plug badla, air filter saaf kiya.
              Parts: 1 Spark Plug, 1 Air Filter.
              Labour: 250 rupaye.
              Sahi hai?"
    Appends AIMessage to state.messages.
    Does not call LLM. Build summary from job_card fields directly.
    """
```

**ask_correct node**
```python
async def ask_correct(state: ScribeState) -> ScribeState:
    """
    Called when technician says "nahi" at confirm step.
    Message: "Theek hai, kya badalna hai batao."
    Resets state.confirmed = False.
    Appends AIMessage to state.messages.
    Does not call LLM.
    """
```

**save node**
```python
async def save(state: ScribeState) -> ScribeState:
    """
    Calls knowledge.store.save_job(state.job_card, raw_transcript).
    save_job embeds the job and stores in Supabase.
    On success: appends AIMessage "Job card save ho gaya. Shukriya!"
    On failure: raises SaveError, caller sends error message over WebSocket.
    Wrapped in LangSmith trace named "scribe.save".
    """
```

### Extraction Chain Prompt (`backend/app/agents/scribe/prompts.py`)

```python
EXTRACTION_SYSTEM_PROMPT = """
You are a job card extraction assistant for a two-wheeler service center in India.
You will receive a technician's narration in Hindi, English, or Hinglish (mixed).
Extract the following fields and return ONLY valid JSON matching this schema:

{
  "vehicle_number": string or null,
  "vehicle_model": string or null,
  "symptom": string or null,
  "diagnosis": string or null,
  "actions": [{"type": "change"|"fix"|"clean", "description": string}],
  "parts": [{"name": string, "quantity": number, "unit": string}],
  "labour_charge": number or null
}

Rules:
- Part names are already normalized before this call. Use them as given.
- Do not invent information not present in the narration.
- If a field is not mentioned, return null for that field or empty list.
- actions.type must be one of: change, fix, clean.
- parts.unit must be one of: piece, ml, litre, set.
- Return ONLY the JSON object. No explanation, no markdown, no preamble.
"""
```

---

## Layer 3: Mentor (Diagnostic + Repair Agent)

### Purpose

Guide a user through diagnosing a vehicle problem and understanding the repair steps, using only past jobs from the knowledge base. Never hallucinate. If the knowledge base has no relevant jobs, say so explicitly.

### MentorState (`backend/app/agents/mentor/state.py`)

```python
from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages

class MentorState(TypedDict):
    messages: Annotated[list, add_messages]   # full conversation history
    symptoms: list[str]                        # confirmed symptoms so far
    ruled_out: list[str]                       # causes user confirmed are not present
    retrieved_jobs: list[dict]                 # jobs fetched from knowledge base
    diagnosis: str | None                      # final diagnosis if reached
    repair_steps: list[str]                    # repair guidance if diagnosis reached
    turn_count: int
```

### Mentor Graph Architecture

```
                    ┌─────────────────────────────────────┐
                    │           MENTOR GRAPH               │
                    └─────────────────────────────────────┘

   START
     │
     ▼
┌──────────────┐
│    listen    │  Parses user's message.
│              │  Extracts: stated symptoms, ruled-out causes.
│              │  Updates state.symptoms and state.ruled_out.
└──────────────┘
     │
     ▼
┌──────────────┐
│   retrieve   │  Embeds current symptoms.
│              │  Semantic search in pgvector.
│              │  Fetches top 5 matching past jobs.
│              │  Updates state.retrieved_jobs.
└──────────────┘
     │
     ▼
┌──────────────────┐
│  enough_to_act   │  Router node. No LLM call.
└──────────────────┘
     │
     ├── not enough info ──────────► ┌───────────────┐
     │   (retrieved_jobs < 2         │  ask_clarify  │  Asks one diagnostic
     │    OR low similarity           │               │  question based on
     │    OR turn_count < 2)          └───────────────┘  retrieved jobs.
     │                                       │
     │                                       ▼
     │                                   (wait for
     │                                  next user turn)
     │                                       │
     │                                       └───────────────► listen (loop)
     │
     └── enough info ──────────────► ┌───────────────┐
                                      │   diagnose    │  Synthesizes diagnosis
                                      │               │  from retrieved_jobs.
                                      └───────────────┘
                                              │
                                              ▼
                                      ┌───────────────┐
                                      │  build_repair │  Extracts repair steps
                                      │               │  from matching jobs.
                                      └───────────────┘
                                              │
                                              ▼
                                      ┌───────────────┐
                                      │    respond    │  Sends diagnosis +
                                      │               │  repair steps to user.
                                      └───────────────┘
                                              │
                                              ▼
                                      ┌───────────────┐
                                      │  check_done   │  Router. Did user ask
                                      └───────────────┘  a follow-up question?
                                              │
                              ┌───────────────┴──────────────┐
                         follow-up                         resolved
                              │                               │
                              └──────────────────────────    END
                                           │
                                           ▼
                                        listen (loop)
```

### Mentor Node Implementations (`backend/app/agents/mentor/nodes.py`)

**listen node**
```python
async def listen(state: MentorState) -> MentorState:
    """
    Takes last HumanMessage from state.messages.
    Calls lightweight extraction chain to pull:
      - new symptoms mentioned
      - things the user confirmed are NOT the problem (ruled_out)
    Appends to state.symptoms and state.ruled_out respectively.
    Increments state.turn_count.
    Wrapped in LangSmith trace named "mentor.listen".
    """
```

**retrieve node**
```python
async def retrieve(state: MentorState) -> MentorState:
    """
    Builds retrieval query from state.symptoms joined as a string.
    Calls knowledge.retrieval.search(query, top_k=5).
    Filters out any jobs whose diagnosis is in state.ruled_out.
    Stores results in state.retrieved_jobs.
    Wrapped in LangSmith trace named "mentor.retrieve".
    """
```

**enough_to_act node (router)**
```python
def enough_to_act(state: MentorState) -> Literal["ask_clarify", "diagnose"]:
    """
    Pure function, no LLM call.
    Returns "diagnose" if ALL of:
      - len(state.retrieved_jobs) >= 2
      - top job similarity score >= 0.75
      - state.turn_count >= 1
    Returns "ask_clarify" otherwise.
    """
```

**ask_clarify node**
```python
async def ask_clarify(state: MentorState) -> MentorState:
    """
    Uses retrieved_jobs to generate one diagnostic question.
    Question should probe for a symptom or check that appears frequently
    in retrieved jobs but has not been confirmed or ruled out yet.

    Example logic:
      - retrieved jobs frequently mention "battery check" → ask "Battery check ki?"
      - retrieved jobs frequently mention "fuel leakage" → ask "Fuel line mein leakage hai?"

    If retrieved_jobs is empty, ask a generic opening question based on symptoms.
    Appends AIMessage to state.messages.
    Wrapped in LangSmith trace named "mentor.ask_clarify".
    """
```

**diagnose node**
```python
async def diagnose(state: MentorState) -> MentorState:
    """
    Builds diagnosis from state.retrieved_jobs only.
    Prompt instructs model:
      - Use ONLY information from the provided past jobs.
      - If jobs are ambiguous, say so.
      - State how many past jobs support this diagnosis.
      - Do not guess beyond what the jobs say.
    Sets state.diagnosis.
    Wrapped in LangSmith trace named "mentor.diagnose".
    """
```

**build_repair node**
```python
async def build_repair(state: MentorState) -> MentorState:
    """
    Extracts repair steps from state.retrieved_jobs.
    Looks at actions and parts fields of matching jobs.
    Builds an ordered list of steps: what to check, what to change, what to clean.
    Sets state.repair_steps.
    Does not call LLM. Pure extraction from retrieved job data.
    """
```

**respond node**
```python
async def respond(state: MentorState) -> MentorState:
    """
    Builds response string from state.diagnosis and state.repair_steps.
    Format:
      "Lagta hai [diagnosis]. [N] similar cases mein yahi tha.
       Karo yeh:
       1. [step 1]
       2. [step 2]
       ...
       Parts jo chahiye: [parts list from jobs]."
    Appends AIMessage to state.messages.
    Does not call LLM. Builds from state fields.
    """
```

**check_done node (router)**
```python
def check_done(state: MentorState) -> Literal["listen", "end"]:
    """
    Pure function, no LLM call.
    Returns "listen" if last HumanMessage contains a question marker
    (?, "kya", "aur", "phir", "kaise").
    Returns "end" otherwise.
    """
```

### Mentor Prompts (`backend/app/agents/mentor/prompts.py`)

```python
LISTEN_SYSTEM_PROMPT = """
You are parsing a technician's message about a vehicle problem.
Extract:
1. symptoms: list of vehicle symptoms or problems mentioned
2. ruled_out: list of causes or parts the user confirmed are NOT the issue

Return ONLY valid JSON:
{"symptoms": [...], "ruled_out": [...]}
No preamble, no explanation.
"""

CLARIFY_SYSTEM_PROMPT = """
You are a senior two-wheeler mechanic helping diagnose a vehicle problem.
You have access to these past job records: {retrieved_jobs}

The technician has described: {symptoms}
They have ruled out: {ruled_out}

Ask ONE short diagnostic question in Hinglish that would help narrow down the problem.
The question should be based on what experienced technicians check in similar past cases.
Under 15 words. End with a question mark.
"""

DIAGNOSE_SYSTEM_PROMPT = """
You are a senior two-wheeler mechanic. Use ONLY the past job records below to diagnose.

Past jobs: {retrieved_jobs}
Symptoms reported: {symptoms}
Ruled out: {ruled_out}

State the most likely diagnosis based on these records.
State how many of the past jobs support this diagnosis.
If the records are insufficient, say "Enough data nahi hai, mechanic se check karwao."
Do not guess beyond what the records show.
Respond in Hinglish, 2-3 sentences maximum.
"""
```

---

## Knowledge Layer

### Embeddings (`backend/app/knowledge/embeddings.py`)

```python
async def embed_text(text: str) -> list[float]:
    """
    Embed a single string.
    Use the model specified in settings.embedding_model.
    Returns list of floats with length settings.embedding_dim.
    """

async def embed_job(job: JobCard) -> list[float]:
    """
    Build a composite string from job fields for embedding:
    "{symptom}. {diagnosis}. Actions: {actions}. Parts: {parts}."
    Then call embed_text on it.
    """
```

### Retrieval (`backend/app/knowledge/retrieval.py`)

```python
async def search(query: str, top_k: int = 5) -> list[dict]:
    """
    Embed query string.
    Run pgvector cosine similarity search against jobs.embedding.
    Return top_k results as list of dicts including similarity score.
    Each result dict: {id, vehicle_model, symptom, diagnosis,
                       actions, parts, labour_charge, similarity_score}
    """
```

### Store (`backend/app/knowledge/store.py`)

```python
async def save_job(job_card: dict, raw_transcript: str | None) -> str:
    """
    Validate job_card as JobCard.
    Embed job using embed_job.
    Insert into Supabase jobs table with embedding.
    Return job id as string.
    """

async def get_job(job_id: str) -> dict:
    """
    Fetch one job by id.
    """
```

---

## Parts Synonym Dictionary (`backend/app/utils/parts_dict.py`)

```python
PARTS_SYNONYMS: dict[str, str] = {
    "plug": "Spark Plug",
    "spark plug": "Spark Plug",
    "sparkplug": "Spark Plug",
    "kaarbo": "Carburetor",
    "carbu": "Carburetor",
    "carburetor": "Carburetor",
    "carburettor": "Carburetor",
    "air filter": "Air Filter",
    "oil filter": "Oil Filter",
    "chain": "Drive Chain",
    "belt": "Drive Belt",
    "battery": "Battery",
    "brake pad": "Brake Pad",
    "brake shoe": "Brake Shoe",
    "tyre": "Tyre",
    "tire": "Tyre",
    "headlight": "Headlight Bulb",
    "indicator": "Indicator Bulb",
    "engine oil": "Engine Oil",
    "coolant": "Coolant",
    "clutch cable": "Clutch Cable",
    "clutch plate": "Clutch Plate",
    "clutch disk": "Clutch Plate",
    "brake cable": "Brake Cable",
    "accelerator cable": "Accelerator Cable",
    "throttle cable": "Accelerator Cable",
    "fuel filter": "Fuel Filter",
    "petcock": "Fuel Valve",
    "fuel valve": "Fuel Valve",
    "shock": "Shock Absorber",
    "shock absorber": "Shock Absorber",
}

def normalize_part_name(raw: str) -> str:
    """
    Lowercase, strip, lookup in PARTS_SYNONYMS.
    Return canonical name if found, else return raw with title case.
    """
    return PARTS_SYNONYMS.get(raw.lower().strip(), raw.strip().title())

def normalize_transcript(transcript: str) -> str:
    """
    Replace all colloquial part names in transcript with canonical names.
    Use word-boundary matching to avoid partial replacements.
    Return normalized transcript string.
    """
```

---

## Seed Data (`backend/scripts/seed_db.py`)

Seed exactly 15 jobs covering common two-wheeler issues. Each record must have all fields populated including raw_transcript (write realistic Hinglish narration) and embedding (compute at seed time).

Required jobs:
1. Honda Activa 6G — won't start, dead spark plug
2. Honda Activa 6G — won't start, choked air filter
3. Hero Splendor+ — excessive chain slack
4. Honda Activa 6G — rear brake not engaging, worn brake shoe
5. Honda Dio — headlight not working, fused bulb
6. Bajaj Pulsar 150 — engine oil change service
7. Honda Activa 6G — battery weak, replaced
8. TVS Jupiter — both tyres replaced
9. Hero Splendor+ — rough idle, carburetor cleaned
10. Honda Activa 6G — clutch cable snapped
11. Honda Dio — left indicator fused
12. Hero Splendor+ — accelerator cable frayed, replaced
13. Honda Activa 6G — coolant low, topped up
14. Bajaj Pulsar 150 — front brake pads worn
15. TVS Jupiter — full service (oil, filter, plug, chain lube)

---

## Code Quality Standards

### General rules
- Python 3.11+ with strict type hints on every function
- Pydantic v2 for all schemas and config
- `async def` everywhere in routes, nodes, and DB calls
- One responsibility per function
- Docstring on every public function
- No business logic in route handlers
- Raise typed exceptions from service layer, catch in route layer

### LangSmith tracing
- Every LangGraph node must be wrapped in a LangSmith trace
- Trace name format: `"{agent}.{node}"` e.g. `"scribe.extract"`, `"mentor.retrieve"`
- Include input state and output state in trace metadata
- Use `LANGCHAIN_TRACING_V2=true` env var to enable globally

### Error handling
- `TranscriptionError`: Groq call failed
- `ExtractionError`: LLM returned invalid JSON after one retry
- `RetrievalError`: pgvector query failed
- `SaveError`: Supabase insert failed
- All errors caught at WebSocket router level, send `"error"` message to frontend, do not close socket

### CORS
In `main.py`, allow origins `["http://localhost:3000"]` in development. Read from env in production.

---

## Implementation Plan

Build in this exact order. Each epic is a logical commit boundary.

---

### Epic 1: Project Scaffold
**Goal**: Repo structure exists, app starts, health check passes.

Steps:
1. Create folder structure exactly as defined above
2. Write `requirements.txt` with: fastapi, uvicorn, pydantic, pydantic-settings, langchain, langgraph, langchain-groq, supabase, groq, langsmith, python-dotenv
3. Write `config.py` using pydantic-settings, loading all env vars from `.env.example`
4. Write `main.py` with FastAPI app, single `GET /health` route returning `{"status": "ok"}`
5. Write `.env.example` with all keys empty
6. Verify: `uvicorn app.main:app --reload` starts without error

**Commit: `feat: project scaffold and health check`**

---

### Epic 2: Database Setup
**Goal**: Schema exists in Supabase, client connects, seed script runs.

Steps:
1. Write `db/migrations/001_initial.sql` exactly as defined above
2. Run migration in Supabase SQL editor
3. Write `db/client.py`: Supabase singleton using `create_client(url, key)`
4. Write `db/models.py`: Pydantic model for a raw DB row
5. Write `schemas/job.py`: `Action`, `Part`, `JobCard`, `SavedJob`
6. Write `scripts/seed_db.py` with all 15 jobs, compute embeddings, insert
7. Run seed script, verify 15 rows in Supabase table

**Commit: `feat: database schema, client, and seed data`**

---

### Epic 3: Knowledge Layer
**Goal**: Can embed text, save a job, search for jobs.

Steps:
1. Write `knowledge/embeddings.py`: `embed_text` and `embed_job`
2. Write `knowledge/store.py`: `save_job` and `get_job`
3. Write `knowledge/retrieval.py`: `search` using pgvector cosine similarity
4. Write `utils/parts_dict.py`: synonym dict, `normalize_part_name`, `normalize_transcript`
5. Write `tests/test_retrieval.py`: search for "start nahi ho raha" and assert at least 2 results
6. Verify search returns correct jobs from seed data

**Commit: `feat: knowledge layer — embeddings, store, retrieval`**

---

### Epic 4: Voice Pipeline
**Goal**: WebSocket connects, audio received, transcription works.

Steps:
1. Write `schemas/ws.py`: `WSMessage` and all message type constants
2. Write `voice/stt.py`: `transcribe()` using Groq SDK
3. Write `voice/session.py`: `VoiceSession` class
4. Write `voice/router.py`: WebSocket endpoint, message routing loop, audio buffer logic
5. Register WebSocket router in `main.py`
6. Write `tests/test_stt.py`: send a sample audio file, assert non-empty transcript
7. Test manually: connect from browser, send audio, receive transcript back as `"transcript"` message

**Commit: `feat: WebSocket voice pipeline and Groq STT`**

---

### Epic 5: Scribe Agent
**Goal**: Full logging conversation works end to end.

Steps:
1. Write `agents/scribe/state.py`: `ScribeState` TypedDict
2. Write `agents/scribe/prompts.py`: `EXTRACTION_SYSTEM_PROMPT`, `FOLLOWUP_QUESTIONS` map
3. Write `agents/scribe/nodes.py`: all 7 nodes (`greet`, `extract`, `check_complete`, `ask_next`, `confirm`, `ask_correct`, `save`)
4. Write `agents/scribe/graph.py`:
   - Define `StateGraph(ScribeState)`
   - Add all nodes
   - Add edges exactly matching the graph architecture diagram above
   - Add `MemorySaver` as checkpointer
   - Compile graph
5. Wire Scribe graph into `voice/router.py`: when `agent_type == "scribe"`, invoke scribe graph with current state
6. Write `tests/test_scribe_graph.py`:
   - Test: narration with all fields → reaches save node
   - Test: narration with missing labour charge → triggers ask_next for labour_charge
   - Test: technician says "nahi" at confirm → triggers ask_correct
7. Run full flow manually over WebSocket

**Commit: `feat: Scribe agent — logging conversation graph`**

---

### Epic 6: Mentor Agent
**Goal**: Full diagnostic conversation works end to end using knowledge base.

Steps:
1. Write `agents/mentor/state.py`: `MentorState` TypedDict
2. Write `agents/mentor/prompts.py`: `LISTEN_SYSTEM_PROMPT`, `CLARIFY_SYSTEM_PROMPT`, `DIAGNOSE_SYSTEM_PROMPT`
3. Write `agents/mentor/nodes.py`: all 7 nodes (`listen`, `retrieve`, `enough_to_act`, `ask_clarify`, `diagnose`, `build_repair`, `respond`, `check_done`)
4. Write `agents/mentor/graph.py`:
   - Define `StateGraph(MentorState)`
   - Add all nodes
   - Add edges exactly matching the graph architecture diagram above
   - Add `MemorySaver` as checkpointer
   - Compile graph
5. Wire Mentor graph into `voice/router.py`: when `agent_type == "mentor"`, invoke mentor graph
6. Write `tests/test_mentor_graph.py`:
   - Test: "Activa start nahi ho rahi, battery theek hai" → triggers ask_clarify (not enough info yet)
   - Test: after 2 turns with matching symptoms → reaches diagnose node
   - Test: response contains job count citation
   - Test: ruled_out causes are excluded from diagnosis
7. Run full diagnostic conversation manually over WebSocket

**Commit: `feat: Mentor agent — diagnostic conversation graph`**

---

### Epic 7: Integration and Cleanup
**Goal**: Both agents work together in one app, errors handled, ready to hand off to frontend.

Steps:
1. Verify CORS is set correctly for `localhost:3000`
2. Verify all LangSmith traces appear in dashboard for both agents
3. Add startup event in `main.py` that verifies Supabase connection and Groq API key
4. Write `README.md` with: setup instructions, env var list, how to run seed script, WebSocket message protocol reference
5. Final manual test: connect as Scribe, log a job, disconnect, connect as Mentor, ask about same symptom, verify mentor returns that job in its answer

**Commit: `feat: integration, error handling, and README`**

---

## Work Arrangement

- Backend and AI: one developer, owns everything under `/backend`
- Frontend: separate developer, owns everything under `/frontend`
- Do not touch `/frontend` directory
- Frontend developer does not touch `/backend` directory
- Coordinate on:
  - WebSocket message schema (defined in `schemas/ws.py`, share as reference)
  - Session ID: frontend generates a UUID on page load, passes as URL param `WS /ws/{session_id}`
  - CORS: backend allows `localhost:3000` in dev
- Share `.env.example` with frontend when Epic 4 is done so they can point to the right WebSocket URL

---

## Out of Scope for This Build

- Authentication and user accounts
- Bill or invoice PDF generation
- Advisor dashboard
- Inventory management
- Languages beyond Hinglish and English
- Real-time streaming transcription (send full audio clip on `audio_end`, not chunk-by-chunk to Groq)
- Any UI work
