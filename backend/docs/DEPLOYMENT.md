# Deployment & Operations Guide

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and generate strong secrets:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"           # DJANGO_SECRET_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # ID_ENCRYPTION_KEY
python -c "import secrets; print(secrets.token_hex(32))"                # ID_HASH_SECRET
```

Key settings:
- `DJANGO_SETTINGS_MODULE`: `config.settings.prod` in production (`config.settings.dev` locally).
- `POSTGRES_*` or `DATABASE_URL`: PostgreSQL 16 connection details.
- `REDIS_URL`: Redis 7 URL for Channels (`redis://redis:6379/0`).
- `AI_SERVICE_URL` & `AI_SERVICE_API_KEY`: `http://ai-service:8000` in Docker Compose.
- `STORAGE_BACKEND`: `local` (dev) or `s3` (private S3/MinIO object storage in prod).
- `ID_IMAGE_RETENTION_DAYS`: Number of days before encrypted ID images are purged (default `30`).

## Docker Compose Deployment

From the repository root:

```bash
docker compose up --build -d
```

Services started:
- `postgres` (PostgreSQL 16 with `postgres_data` volume & `pg_isready` healthcheck; internal Docker network only, no public port)
- `redis` (Redis 7 with `redis_data` volume & `redis-cli ping` healthcheck; powers Django `CACHES` (`RedisCache`) and Channels (`RedisChannelLayer`); internal Docker network only)
- `ai-service` (trains models on build; mounts `ai_registry_data` to `/app/registry`; bound to `127.0.0.1:8000`)
- `backend` (waits for healthy DB/Redis/AI, runs `migrate`, `seed_initial_data`, `collectstatic`, launches `daphne`, exposes `:8001` with `/api/v1/health/` check covering DB, cache/Redis, and AI service)

## Initial Main Admin Creation

```bash
docker compose exec backend python manage.py createsuperuser
```

## Periodic Retention Cleanup

Schedule the National-ID image expiration cleanup job daily:

```bash
# Linux cron / container job
python manage.py cleanup_expired_id_documents
```

## Running Tests

### Backend (`pytest`)
```bash
cd backend
pytest -v
```

### AI Service (`unittest`)
```bash
cd ai-service
python -m sanaii_ai.train_all --fast
python -m unittest discover -s tests -v
```
