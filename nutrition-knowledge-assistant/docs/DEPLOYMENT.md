# Stage 4 local database deployment

The current infrastructure starts a PostgreSQL 16 database with the pgvector extension and a one-shot migration service. It does not start an API, ingestion worker, or frontend.

## Prerequisites

- Docker Engine and Docker Compose v2.
- A local secret supplied as `POSTGRES_PASSWORD`; do not commit a real `.env` file.

## Start and migrate

```powershell
$env:POSTGRES_PASSWORD = "local-development-secret"
docker compose up --build db migration
```

The `db` healthcheck must pass before the `migration` service runs `alembic upgrade head`. The database uses the named `pgdata` volume. To inspect migration status:

```powershell
docker compose run --rm migration alembic current
```

To roll back the Stage 4 revision in a disposable local database:

```powershell
docker compose run --rm migration alembic downgrade 0001_initial_schema:base
```

Do not run downgrade against a shared or user database. The migration enables pgvector and creates only the Stage 4 provenance/licensing tables. It does not seed real WHO, USDA, or other external content.

## Configuration

See `.env.example` for placeholder names. `DATABASE_URL` is required by the backend settings and must use PostgreSQL with the psycopg driver. Embedding model and dimensions remain unset/provisional; the ORM uses an unbounded pgvector column until D-011 is resolved.

The Compose file requires `POSTGRES_PASSWORD` through variable interpolation and does not include OpenAI or Langfuse credentials. Production deployments must use a secret manager and an authenticated operator boundary.

## Current validation limitation

This workspace currently has no Docker/Podman/psql executable, so clean-PostgreSQL apply/rollback has not been executed here. Offline Alembic SQL generation and ORM/unit tests are run in the backend virtual environment. A CI or operator environment with Docker must execute the clean database smoke test before claiming deployment readiness.
