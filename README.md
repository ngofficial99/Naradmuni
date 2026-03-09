# Naradmuni

Naradmuni is a central context management platform for microservices.  
It ingests service repositories, analyzes them with Claude, stores structured service context, and exposes that context through API + chat.

## Features

- Service onboarding from GitHub repository URL
- Framework-aware repository analysis (Play, Spring, FastAPI, Django, Express, K8s Operator, generic fallback)
- Context extraction and storage across six sections:
  - `overview`
  - `apis`
  - `models`
  - `auth`
  - `dependencies`
  - `config`
- API endpoint extraction and query
- Manual sync and webhook-triggered sync
- Sync history tracking (`in_progress`, `success`, `failed`)
- Chat interface for querying service context
- GitHub + Anthropic key management from account settings

## Tech Stack

- Backend: FastAPI, SQLAlchemy (async), Alembic, Celery
- Frontend: React + Vite + TypeScript + TanStack Query + Zustand + Tailwind
- Database: PostgreSQL
- Queue/Broker: Redis
- AI: Anthropic Claude API

## Repository Structure

```text
backend/      FastAPI app, models, migrations, sync/context services
frontend/     React application
database/     DB-related assets
mcp-server/   Reserved for future MCP integration
scheduler/    Reserved for future scheduler integration
```

## Prerequisites

- Python 3.9+
- Node.js 18+
- PostgreSQL running locally
- Redis running locally (or via Docker)

## Local Setup

### 1) Start Redis

```bash
docker run -d --name context-redis -p 6379:6379 redis:alpine
```

### 2) Configure backend environment

Create `backend/.env` with required values:

```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/context_db
REDIS_URL=redis://localhost:6379
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
SECRET_KEY=replace-with-random-secret
GITHUB_TOKEN=your-github-token
ANTHROPIC_API_KEY=your-anthropic-key
```

### 3) Run backend

```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 4) Run frontend

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 3000
```

Open:

- Frontend: `http://127.0.0.1:3000`
- Backend docs: `http://127.0.0.1:8000/docs`

## Core API Endpoints

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/services/`
- `POST /api/v1/services/`
- `POST /api/v1/services/{service_name}/sync`
- `DELETE /api/v1/services/{service_name}`
- `GET /api/v1/contexts/{service_name}`
- `POST /api/v1/chat/message`

## Operational Notes

- Sync runs in background tasks for manual triggers.
- If sync fails at clone stage with `403`, the GitHub token lacks repository access.
- First sync performs deeper analysis; resync runs with tighter limits.

## Security Notes

- Do not commit `.env` files or API keys.
- Tokens are encrypted before being stored in DB.
- Use least-privilege GitHub tokens (`Contents: Read` + `Metadata: Read` for relevant repos).

## Status

Naradmuni is functional and actively iterated.
