# AI-First CRM HCP Module

Technical reference implementation for a life-sciences field representative workflow focused on the **Log Interaction** screen.

The module supports two interaction-capture paths:

- **Structured form:** fast entry for known CRM fields such as HCP, channel, products, samples, sentiment, notes, and follow-up.
- **Conversational chat:** a LangGraph agent uses Groq `gemma2-9b-it` to interpret rep notes, call CRM tools, and produce a compliant summary.

## Stack

- Frontend: React, Redux Toolkit, Vite, Google Inter, lucide-react icons
- Backend: Python, FastAPI, SQLAlchemy
- Agent: LangGraph
- LLM: Groq `gemma2-9b-it` by default, configurable to `llama-3.3-70b-versatile`
- Database: SQLAlchemy-compatible Postgres or MySQL; SQLite fallback for local demo

## LangGraph Agent Role

The LangGraph agent is the orchestration layer between natural-language field-rep input and deterministic CRM actions. It keeps the rep in a conversational workflow while ensuring that important actions are executed through auditable tools. The LLM does interpretation, summarization, extraction, and tool selection; the tools perform trusted CRM operations against the database.

In this design, the agent:

- Interprets free-text visit notes and decides whether to log, edit, retrieve, check, or schedule.
- Uses HCP context such as specialty, segment, channel preference, and consent status.
- Extracts products, topics, objections, opportunities, sentiment, samples, compliance flags, and next best action.
- Routes sensitive wording through compliance checks before saving or recommending follow-up.
- Returns concise responses that a field representative can act on immediately.

## Agent Tools

| Tool | Sales activity | What it does |
| --- | --- | --- |
| `log_interaction` | Capture field visit or remote touchpoint | Persists the interaction; uses the LLM to summarize notes, extract entities, identify objections/opportunities, create compliance flags, and recommend the next best action. |
| `edit_interaction` | Correct or enrich an existing CRM record | Updates logged data by interaction ID; if notes change, it re-runs summarization, extraction, compliance review, and next-best-action generation. |
| `fetch_hcp_profile` | Pre-call planning | Retrieves HCP specialty, institution, segment, channel preference, consent status, and last interaction date. |
| `retrieve_interaction_history` | Account continuity | Pulls recent interaction summaries so the rep can avoid duplicate messaging and continue prior clinical or access discussions. |
| `schedule_follow_up` | Post-call execution | Creates a follow-up task with owner, due date, type, description, and optional interaction linkage. |
| `suggest_next_best_action` | Sales prioritization | Recommends a compliant next step based on HCP segment and recent interaction context. |
| `run_compliance_check` | Promotional governance | Flags risky language such as off-label terms, inappropriate inducements, or unapproved claims for review. |

## Key Backend Paths

- `POST /api/interactions`: structured form logging.
- `PATCH /api/interactions/{interaction_id}`: edit logged data.
- `POST /api/agent/message`: conversational LangGraph agent entrypoint.
- `GET /api/hcps`: seeded HCP profile options.
- `GET /api/interactions?hcp_id=1`: recent interaction timeline.

## Local Setup

Backend:

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set GROQ_API_KEY to a new token from Groq Console
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Database

For a Postgres-backed run:

```bash
docker compose up -d db
```

Then set:

```env
DATABASE_URL=postgresql+psycopg://crm:crm@localhost:5432/ai_first_crm
```

For MySQL, set:

```env
DATABASE_URL=mysql+pymysql://crm:crm@localhost:3306/ai_first_crm
```

## Notes

- The app includes a SQLite local fallback so reviewers can run it without provisioning a database first.
- Without `GROQ_API_KEY`, the API returns a clear agent message and the structured form still works with a deterministic local extraction fallback.
- The submitted requirement that LangGraph and an LLM are mandatory is implemented in `backend/app/agent.py` and `backend/app/services.py`.
