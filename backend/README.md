# Sanai'i Network Backend (صنايعي)

Production Django + DRF + Django Channels backend for **Sanai'i Network**, an AI-powered professional networking and job-matching platform for skilled craftsmen in Egypt.

## Stack

- **API Framework:** Python 3.12 · Django 5.1 · Django REST Framework · SimpleJWT · drf-spectacular (OpenAPI 3)
- **Database:** PostgreSQL 16 (Django ORM, UUID primary keys)
- **Real-time Messaging & Notifications:** Django Channels 4 + Daphne (ASGI) + Redis 7
- **AI Microservice Integration:** `httpx` client calling the separate Flask AI service (`AI_SERVICE_URL`)
- **Security:** Fernet (AES-CBC + HMAC-SHA256) encrypted private storage for National-ID images, HMAC-SHA256 keyed digests for duplicate ID detection, strict RBAC & trade-scoped Sub-Admin enforcement

## Quick Start (Docker Compose)

From the repository root:

```bash
docker compose up --build
```

This starts PostgreSQL (`5432`), Redis (`6379`), the Flask AI service (`8000`), and the Django ASGI backend (`8001`).

- Swagger UI: `http://localhost:8001/api/v1/docs/`
- ReDoc: `http://localhost:8001/api/v1/redoc/`
- OpenAPI Schema: `http://localhost:8001/api/v1/schema/`
- Health Check: `http://localhost:8001/api/v1/health/`

## Local Development Setup

### Linux / macOS

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with PostgreSQL, Redis, SECRET_KEY, ID_ENCRYPTION_KEY, ID_HASH_SECRET
python manage.py migrate
python manage.py seed_initial_data
daphne -b 0.0.0.0 -p 8001 config.asgi:application
```

### Windows (PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py seed_initial_data
daphne -b 0.0.0.0 -p 8001 config.asgi:application
```

> **Local dev without PostgreSQL/Redis:** set `USE_SQLITE=True` and `USE_IN_MEMORY_CHANNELS=True` in `.env` for quick local iteration; always test against PostgreSQL + Redis in Docker or CI before merging.

## Running Tests

```bash
cd backend
pytest -v
```

## Documentation Index

- [Architecture & Assumptions](docs/ARCHITECTURE.md)
- [Database Schema & ERD](docs/DATABASE_SCHEMA.md)
- [API & WebSocket Reference](docs/API_REFERENCE.md)
- [Authorization & RBAC Matrix](docs/AUTHORIZATION.md)
- [AI Microservice Integration](docs/AI_INTEGRATION.md)
- [Security & Sensitive Data Handling](docs/SECURITY.md)
- [Deployment & Operations](docs/DEPLOYMENT.md)
