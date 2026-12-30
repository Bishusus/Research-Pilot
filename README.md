# ResearchPilot

ResearchPilot is a full-stack AI research and report-generation application. It combines a React workspace with a FastAPI backend that plans research questions, searches the web, verifies sources, extracts evidence, evaluates coverage, and produces citation-backed reports.

The frontend can run with a built-in mock engine or connect to the live FastAPI API. The backend supports human review checkpoints, resumable workflow recovery, Server-Sent Events (SSE), PostgreSQL persistence, and PDF/DOCX exports.

## Features

- Create research projects from a topic, depth, report type, and audience
- Generate and edit research questions before execution
- Run staged web research with live progress events
- Screen sources for relevance, authority, recency, independence, and evidence quality
- Extract evidence with source and limitation context
- Evaluate question coverage and run limited additional search rounds
- Review synthesized findings and contradictions before report generation
- Generate reports with deterministic citation checks and quality revisions
- Edit, save, regenerate, and export reports
- List research history, saved reports, and analytics
- Run entirely with mock data or switch to the real backend

## Technology stack

### Frontend

- React 18 and TypeScript
- Vite 6
- React Router
- Tailwind CSS
- Radix UI primitives
- Framer Motion
- Recharts
- `docx` for browser-side report generation

### Backend

- Python 3.12
- FastAPI and Uvicorn
- Pydantic settings
- SQLAlchemy and asyncpg
- Alembic
- LangGraph
- OpenRouter-compatible LLM APIs
- Tavily web search
- ReportLab and python-docx

### Infrastructure

- PostgreSQL 16
- Docker Compose

## Project structure

```text
.
|-- src/                    React frontend
|   |-- components/         Feature and reusable UI components
|   |-- context/            Research, theme, and toast state
|   |-- data/               Mock projects, reports, and analytics
|   |-- hooks/              Live research hooks
|   |-- lib/                Constants and export utilities
|   |-- pages/              Route-level pages
|   |-- services/           Mock and FastAPI service layers
|   `-- types/              Shared frontend types
|-- backend/
|   |-- app/
|   |   |-- api/v1/         REST and SSE endpoints
|   |   |-- core/           Settings, security, and errors
|   |   |-- database/       Async database setup
|   |   |-- graph/          LangGraph workflow and state
|   |   |-- llm/            OpenRouter model and prompts
|   |   |-- models/         SQLAlchemy models
|   |   |-- schemas/        Pydantic API models
|   |   |-- services/       Research, report, and workflow services
|   |   `-- tools/          Search and web scraping tools
|   |-- alembic/            Database migrations
|   `-- tests/              Backend test suite
|-- docker-compose.yml       PostgreSQL and backend services
|-- package.json             Frontend scripts and dependencies
`-- README.md
```

## Prerequisites

Choose one of the setup options below.

- Node.js 20 or newer
- npm
- Docker Desktop for the Compose setup
- Python 3.12 and PostgreSQL for a native backend setup
- OpenRouter API key for LLM operations
- Tavily API key for real web search

## Frontend-only demo

The mock engine is the default, so no database or backend is required.

```powershell
npm install
npm run dev
```

Open <http://127.0.0.1:5173>.

Useful frontend scripts:

```powershell
npm run dev        # Start Vite with hot reload
npm run typecheck  # Run TypeScript checking
npm run build      # Type-check and create a production build
npm run preview    # Serve the production build
```

Mock workspaces and report state are persisted in browser `localStorage` under `researchpilot:workspace:v1`.

## Run with Docker Compose

This starts PostgreSQL and the FastAPI backend. It does not start the Vite frontend.

1. Copy the backend environment template:

```powershell
Copy-Item backend/.env.example backend/.env
```

2. Add your `OPENROUTER_API_KEY` and `TAVILY_API_KEY` values in `backend/.env`.

3. Start the backend dependencies:

```powershell
docker compose up --build
```

4. Wait for the backend health check, then verify:

- API: <http://127.0.0.1:8000/>
- API documentation: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/api/v1/health>

The backend container runs Alembic migrations before starting Uvicorn.

Stop the services with:

```powershell
docker compose down
```

To remove the persisted PostgreSQL volume as well:

```powershell
docker compose down -v
```

## Run the full stack locally

### 1. Configure the backend

```powershell
Copy-Item backend/.env.example backend/.env
```

Set at least:

```dotenv
DATABASE_URL=postgresql+asyncpg://researchpilot:researchpilot@localhost:5432/researchpilot
OPENROUTER_API_KEY=your-openrouter-api-key
OPENROUTER_MODEL=openai/gpt-4o-mini
TAVILY_API_KEY=your-tavily-api-key
FRONTEND_URL=http://localhost:5173,http://127.0.0.1:5173
```

If a local PostgreSQL instance is not already running, start only that service:

```powershell
docker compose up db
```

### 2. Install and migrate the backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

For a dependency-only SQLite demo, set this in `backend/.env`:

```dotenv
DATABASE_URL=sqlite+aiosqlite:///./researchpilot.db
AUTO_CREATE_TABLES=true
```

SQLite mode is primarily intended for local demos and tests. PostgreSQL is the supported persistent setup for workflow recovery and checkpoints.

### 3. Configure and start the frontend

From the project root:

```powershell
Copy-Item .env.example .env
npm install
npm run dev
```

Set the frontend environment to live API mode:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
VITE_USE_MOCKS=false
```

Restart Vite after changing frontend environment variables.

## Environment reference

Frontend variables are defined in `.env.example`:

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000/api/v1` | FastAPI API prefix |
| `VITE_USE_MOCKS` | `true` | Use mock data unless explicitly set to `false` |

Backend variables are documented in `backend/.env.example`. Important options include:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL or SQLite SQLAlchemy database URL |
| `OPENROUTER_API_KEY` | LLM provider API key |
| `OPENROUTER_MODEL` | OpenRouter model identifier |
| `TAVILY_API_KEY` | Tavily web-search API key |
| `FRONTEND_URL` | Comma-separated CORS origins |
| `SEARCH_MAX_RESULTS_PER_QUERY` | Maximum search results per query |
| `COVERAGE_MIN_EVIDENCE_PER_QUESTION` | Minimum evidence before coverage passes |
| `COVERAGE_MAX_ADDITIONAL_ROUNDS` | Maximum additional search rounds |
| `REPORT_MAX_REVISIONS` | Maximum report quality revision passes |
| `REPORT_QUALITY_THRESHOLD` | Minimum quality score required for report acceptance |
| `WORKFLOW_RECOVER_ON_STARTUP` | Resume or repair interrupted workflow tasks |
| `AUTO_CREATE_TABLES` | Create tables without Alembic; intended for quick SQLite demos |
| `RATE_LIMIT_PER_MINUTE` | API rate limit per client |

## Research workflow

1. The frontend creates a research project and a research plan.
2. The user reviews and approves the plan and its questions.
3. LangGraph executes web searches and source verification.
4. Source candidates are screened against explicit quality criteria.
5. Evidence is extracted and linked to questions and sources.
6. Coverage is calculated; insufficient questions can trigger additional search rounds.
7. Findings and claims are synthesized and presented for review.
8. The user approves findings before report generation.
9. The report writer generates sections with citations.
10. Deterministic checks and LLM quality evaluation can trigger revisions.
11. Accepted reports can be edited, saved, and exported.

The research and report workflows expose `SSE` progress events and recover interrupted tasks from persisted workflow state.

## API overview

Interactive OpenAPI documentation is available at `/docs` when the backend is running.

| Area | Endpoints |
| --- | --- |
| Health | `GET /api/v1/health` |
| Research | `POST/GET /api/v1/research`, `GET/DELETE /api/v1/research/{id}` |
| Planning | `GET /api/v1/research/{id}/plan`, `POST /api/v1/research/{id}/approve-plan` |
| Sources and evidence | `GET /api/v1/research/{id}/sources`, `GET /api/v1/research/{id}/evidence` |
| Findings | `GET /api/v1/research/{id}/findings`, `POST /api/v1/research/{id}/approve-findings` |
| Workflow | `GET /api/v1/research/{id}/events`, `POST /api/v1/research/{id}/cancel`, `POST /api/v1/research/{id}/follow-up` |
| Reports | `GET/PATCH /api/v1/reports/{id}`, `PATCH /api/v1/reports/{id}/sections/{key}`, `POST /api/v1/reports/{id}/sections/{key}/regenerate` |
| Report generation | `POST /api/v1/research/{id}/generate-report` |
| Evaluations | `GET /api/v1/reports/{id}/evaluations` |
| Exports | `GET /api/v1/reports/{id}/export/pdf`, `GET /api/v1/reports/{id}/export/docx` |
| Analytics | `GET /api/v1/analytics` |

Live progress is streamed from:

```text
GET /api/v1/research/{research_id}/events
```

## Testing

Install backend development dependencies:

```powershell
cd backend
python -m pip install -r requirements-dev.txt
pytest
```

Run frontend checks:

```powershell
npm run typecheck
npm run build
```

## Routes

| Route | Purpose |
| --- | --- |
| `/` | Dashboard |
| `/research/new` | Create a research brief |
| `/research/plan` | Review and edit the research plan |
| `/research/:id/live` | Monitor live workflow progress |
| `/research/:id/results` | Review findings, evidence, coverage, and sources |
| `/reports/:id` | Read and edit a report |
| `/history` | Browse and filter research projects |
| `/saved` | Browse saved reports |
| `/analytics` | View research and source analytics |
| `/settings` | Configure profile and workspace preferences |

## Current limitations

- No user authentication or multi-user authorization is implemented.
- Mock projects, sources, analytics, and report state are demonstration data.
- Live API mode requires valid OpenRouter and Tavily credentials.
- Settings preferences and email notification options are stored locally or as configuration, not as a complete notification service.
- Mock mode does not provide backend PDF/DOCX downloads.
