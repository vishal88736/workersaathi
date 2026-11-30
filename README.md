# WorkerSaathi

WorkerSaathi helps workers in India talk through workplace problems, review what the app understood, and prepare a message they can edit and send. The voice workspace also links to local wage orders, worker registration, welfare information, and official grievance routes.

## Run locally

The sample pay case works with Python 3.12 and starts without API keys.

```bash
git clone https://github.com/vishal88736/workersaathi.git
cd workersaathi/backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On Windows PowerShell, activate the environment with `& .\.venv\Scripts\Activate.ps1`. Open [WorkerSaathi](http://127.0.0.1:8000/voice). FastAPI serves the browser app and [API documentation](http://127.0.0.1:8000/docs).

### Try the sample case

1. Select **Try a sample case** and send the prefilled ₹15,000 amount.
2. Enter `last week` when asked for the pay period.
3. Correct it with `₹1,500, not ₹15,000`.
4. Enter `yes`, then edit or copy the draft. The confirmed amount is ₹1,500.

Open **State guides** to browse independently of the sample. Choose a workplace location and filter by topic to see summaries, source links, and verification dates.

### Configure live speech

Copy [backend/.env.example](backend/.env.example) to `backend/.env` and fill the credentials for the features you plan to use. Restart the backend after changing them.

| Setting | Purpose |
| --- | --- |
| `WISPR_FLOW_API_KEY` | Uses the Wispr Flow developer API for speech recognition. Install FFmpeg on the machine running the backend. |
| `PIPER_VOICE_DIR` | Optional path to installed Piper voice models for server-generated reply audio. |
| `LLM_API_KEY` | Enables the general-purpose conversation agent. The guided pay flow also runs without an LLM key. |
| `EMBEDDING_API_KEY` | Enables embeddings for a compatible rebuilt Qdrant index. |

Microphone access requires localhost or HTTPS. For mobile use, open the deployed HTTPS address and allow microphone access. Tap **Read** to hear a reply if autoplay is blocked. The [backend guide](backend/README.md#run) explains how to configure server-generated audio.

Wispr developer access is approval-based. The public API leaves speech model selection to Wispr. [Wispr developer quickstart](https://api-docs.wisprflow.ai/quickstart) · [Wispr API schema](https://api-docs.wisprflow.ai/request_schema)

## Legal knowledge

The active corpus contains 62 searchable records, including 26 in the [state dataset](backend/knowledge/workersaathi/json/state_knowledge.json) across 11 states and Delhi. Coverage includes wage rules and notices, workplace injury routes, platform grievances, worker registration, and welfare. Each local record includes its location, issue categories, source, legal status, and verification date. Published provisions with unconfirmed commencement carry that label.

- `GET /api/v1/knowledge/stats` returns coverage counts.
- `GET /api/v1/knowledge/states/Maharashtra` returns the records for a location.
- `GET /api/v1/knowledge/sources?state=Bihar` returns that location’s source directory.

Keyword retrieval uses the current corpus. Hybrid retrieval requires a matching Qdrant index. Follow the [backend guide](backend/README.md#knowledge-base) to rebuild it. WorkerSaathi helps organize a case and find sources. Eligibility and available routes depend on the facts and the underlying notices.

## Project layout

| Path | Responsibility |
| --- | --- |
| `backend/app/` | FastAPI, case handling, speech providers, legal retrieval, and evidence workflows |
| `backend/knowledge/` | Compiled records and cited source material |
| `backend/tests/` | API, case, speech adapter, and state retrieval tests |
| `frontend/` | Responsive HTML, CSS, and JavaScript served at `/voice` |
| `backend/Dockerfile` and `render.yaml` | Container build and hosting configuration |

From `backend/`, run the tests with the virtual environment active.

```bash
python -m pip install pytest
python -m pytest -q tests app/agent/test_orchestrator.py
```

The voice adapter test uses a mocked Wispr response and checks the FFmpeg conversion when FFmpeg is installed. The sample case uses fictional details.
