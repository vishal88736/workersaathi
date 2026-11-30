# WorkerSaathi — Backend

FastAPI service that powers the WorkerSaathi voice agent: REST + WebSocket API,
deterministic case state machine, hybrid RAG legal retrieval, safety escalation,
evidence generation and SQLite persistence.

The static voice client lives in [`../frontend`](../frontend) and is served by
this service (`GET /voice`).

## Layout

| Path | Purpose |
|------|---------|
| `app/main.py` | FastAPI app: routers, CORS, frontend mount, `--voice` CLI runner |
| `app/config.py` | Settings loaded from `.env` (Pydantic Settings) |
| `app/api/` | HTTP endpoints for sessions, conversation, knowledge, and action plans |
| `app/agent/` | Orchestration: tool dispatch, prompts, classification, tool registry |
| `app/case/` | Case state machine: enums, fields, `CaseManager` |
| `app/rag/` | Legal knowledge engine: loaders, chunker, embeddings, Qdrant, retriever, reranker, validator |
| `app/voice/` | Wispr Flow speech recognition and optional local Piper reply audio |
| `app/evidence/` | Action planning from retrieved sources |
| `app/db/` | SQLite persistence (cases, events, plans, evidence) |
| `app/safety/` | Emergency escalation guardrails |
| `knowledge/` | Legal knowledge base (JSON research packages, source registry, coverage matrix) |
| `data/` | Runtime data: `worker_cases.db` + committed Qdrant vector store |
| `scripts/` | Utilities: `embed.py` |
| `tests/` | Test suite |

## Run

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

- Voice client: `http://127.0.0.1:8000/voice`
- Swagger docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/v1/health`
- Choose **Try a sample case** at `/voice` to complete the missing-pay flow without API keys. Send the sample amount, enter a pay period, correct the amount, and confirm to get an editable draft.

For live microphone input, install FFmpeg, copy `.env.example` to `.env`, and set `WISPR_FLOW_API_KEY` from the Wispr developer platform. Wispr chooses the speech model served to the account.

For optional server-generated replies, install the Piper executable and set `PIPER_VOICE_DIR` to a folder containing the `en_US-lessac-medium.onnx` or `hi_IN-rohan-medium.onnx` voice model and its matching `.onnx.json` file. The backend sends WAV audio when a model is available for the reply language. The app also supports local browser voices and shows the reply as text. Mobile microphone input uses HTTPS and the phone’s permission prompt.

> `data/`, `knowledge/` and `scripts/` are resolved relative to the repository
> root's `backend/` folder (via `Path(__file__)`), so the commands above work
> from any working directory as long as the package is importable.

## Knowledge base

The central corpus includes the wage claim form, worker registration, grievance committees, SAMADHAN, e-Shram, PM-SYM, PMJJBY, PMSBY, APY, PM-JAY, and NALSA free legal aid.

The state pack in `knowledge/workersaathi/json/state_knowledge.json` contains 26 sourced records across Bihar, Jharkhand, Karnataka, Kerala, Maharashtra, Odisha, Rajasthan, Tamil Nadu, Telangana, Uttar Pradesh, West Bengal, and Delhi. Topics vary by location. They include wage orders and claims, platform payout and termination, construction and informal worker welfare, and injury claims. Each record includes its source, jurisdiction, issue categories, legal status, and verification date. Published Acts that require separate commencement notifications are marked unconfirmed when commencement was not established. Wage-order records direct the worker to the relevant date and employment category.

The state pack replaces seven older state rows in the active corpus. The current database supplies 62 searchable records before chunking. Use `GET /api/v1/knowledge/states/{state}` to inspect a location’s records, `GET /api/v1/knowledge/stats` to see counts by location, and `GET /api/v1/knowledge/sources?state=Bihar` for the state’s source directory.

Keyword retrieval uses this corpus immediately. Build a matching vector index offline to enable hybrid retrieval with the expanded corpus.

```bash
ollama pull qwen3-embedding:8b
python -m app.rag.pipeline --index     # rebuild index
python -m app.rag.pipeline --test      # retrieval quality checks
python -m scripts.embed                # resume-friendly embedding runner
```

## Tests

```bash
python -m app.agent.test_orchestrator
python -m app.agent.test_scenarios
python -m app.rag.pipeline --test
```

## Deploy

`Dockerfile` here is built with the **repository root** as context (it also copies
`../frontend`):

```bash
docker build -f backend/Dockerfile -t workersaathi .
docker run -p 8000:8000 --env-file backend/.env workersaathi
```

`render.yaml` and `railway.toml` in the repository root point at
`backend/Dockerfile`.
