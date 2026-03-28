# Radiology Smart Clinical Notes API

FastAPI backend for voice-to-report conversion with template auto-population and AI impression generation.

**Python project root:** `backend/backend` (the folder that contains `app/`, `requirements.txt`, and `alembic.ini`).  
All commands below assume your shell’s current directory is that folder (from the repo root: `cd backend\backend` on Windows, or `cd backend/backend` on macOS/Linux).

> **Tip:** If you prefer a single `backend` folder, you can move everything from `backend/backend/` up into `backend/` and delete the empty inner folder—then adjust paths below accordingly.

## Local Setup

### Prerequisites

- Python 3.11+
- PostgreSQL 15 (or Cloud SQL via proxy)
- [Cloud SQL Proxy](https://cloud.google.com/sql/docs/mysql/connect-auth-proxy) (when connecting to Cloud SQL)

### 1. Create Virtual Environment

```bash
cd backend/backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Environment Variables

Copy `.env.example` to `.env` and fill in values:

```bash
cp .env.example .env
```

**Local PostgreSQL:**

```
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/radiology
```

**Cloud SQL via Proxy:**

1. Start the proxy: `cloud_sql_proxy -instances=PROJECT_ID:us-central1:radiology-db=tcp:5432`
2. Use: `DATABASE_URL=postgresql+asyncpg://postgres:PASSWORD@localhost:5432/radiology`

### 4. Run Migrations

```bash
alembic upgrade head
```

### 5. (Optional) Seed Sample Data

```bash
python -m scripts.seed_data
```

### 6. Start the Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API will be available at `http://localhost:8000`. Open `http://localhost:8000/docs` for Swagger UI.

### Migrations

Create a new migration after model changes:

```bash
alembic revision --autogenerate -m "Description of changes"
alembic upgrade head
```

### Health Check

```bash
curl http://localhost:8000/health
```

Expected response: `{"status": "ok", "service": "radiology-api"}`
