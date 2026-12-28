# ISTARON INTELLIGENCE
**Multi-Source Digital Intelligence & Investigation Platform**  
*One Search. Multiple Intelligence Sources. One Consolidated Report.*

## Architecture Overview
- **Backend**: Python, FastAPI, Pydantic, HTTPX, SQLAlchemy 2.0, Alembic, Argon2id, Fernet encryption, ReportLab (7-page A4 PDF dossiers), Celery + Redis.
- **Frontend**: React, TypeScript, Tailwind CSS, Lucide Icons (20 functional sections).
- **Database**: PostgreSQL (production via `DATABASE_URL`) / SQLite (local dev/test) with 17 relational models and user-level isolation.

## Quick Start (Local Development)
### 1. Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
API docs available at `http://127.0.0.1:8000/docs`.

### 2. Frontend
```powershell
cd frontend
npm run dev
```
UI available at `http://localhost:5173`.

## Production Deployment (Docker)
Copy `.env.example` to `.env`, set `SECRET_KEY`, `API_KEY_ENCRYPTION_KEY`, and `DATABASE_URL`, then run:
```bash
docker compose up --build -d
```

## Documentation
- [Provider Configuration Guide](docs/PROVIDER_GUIDE.md)
- [Testing Documentation](docs/TESTING.md)
- [Environment Example](.env.example)
