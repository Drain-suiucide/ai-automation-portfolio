# Agent 03/04 Handoff — Knowledge Sources and Database Infrastructure

**Date:** 2026-11-29
**Status:** Stage 4 implementation complete; clean Docker/PostgreSQL validation pending in an environment with Docker.

## Implementation Summary

Stage 4 now has a rights-aware source catalog and a PostgreSQL/pgvector persistence foundation. WHO, USDA, NIH ODS, CDC, FDA, and PubMed remain metadata-only candidates with unknown licensing and `ingestion_eligible=false`. No real external documents were downloaded or ingested. Synthetic fixtures are clearly marked and are excluded from production ingestion.

The backend includes SQLAlchemy 2.x models, Alembic configuration and initial migration, PostgreSQL/pgvector support, environment settings, repository contracts, and a fail-closed licensing gate. The task stops before the full ingestion pipeline, retrieval, API, generation, or frontend.

## Files Created

### Knowledge sources

- `data/sources/catalog.json`
- `data/fixtures/README.md`
- `data/fixtures/synthetic_sources.json`
- `docs/sources/SOURCE_CATALOG.md`
- `docs/sources/SOURCE_METADATA_STANDARD.md`
- `docs/sources/REVIEW_POLICY.md`
- `tests/test_source_catalog.py`

### Backend and persistence

- `backend/pyproject.toml`
- `backend/alembic.ini`
- `backend/alembic/env.py`
- `backend/alembic/versions/0001_initial_schema.py`
- `backend/app/__init__.py`
- `backend/app/core/__init__.py`
- `backend/app/core/config.py`
- `backend/app/db/__init__.py`
- `backend/app/db/base.py`
- `backend/app/db/models.py`
- `backend/app/db/session.py`
- `backend/app/db/health.py`
- `backend/app/repositories/__init__.py`
- `backend/app/repositories/contracts.py`
- `backend/app/repositories/sqlalchemy.py`
- `backend/tests/test_models.py`
- `backend/tests/test_migrations.py`
- `backend/tests/test_repositories.py`
- `backend/tests/test_config.py`

### Infrastructure and deployment

- `.env.example`
- `docker-compose.yml`
- `backend/Dockerfile`
- `docs/DEPLOYMENT.md`

## Files Modified

- `docs/DATA_MODEL.md` — synchronized conceptual model with implemented rights fields, `LicenseEvidence`, and unbounded provisional vector dimension.
- `docs/interfaces/INGESTION_INTERFACE.md` — added source/version license evidence and eligibility fields.
- `docs/REQUIREMENTS_TRACEABILITY.md` — recorded Stage 4 coverage and PostgreSQL environment limitation.
- `docs/ARCHITECTURE_OPEN_QUESTIONS.md` — recorded provisional embedding dimension and pending clean DB validation.
- `docs/ROADMAP.md` — marked Stage 4 complete with validation limitation.
- `README.md` — updated project status.

## Models and relationships

Implemented tables:

- `sources` → `documents` → `document_versions` → `chunks` → `embeddings`;
- `document_versions` → append-only `license_evidence`;
- `sources` and optional `document_versions` → `ingestion_jobs`.

Foreign keys use `RESTRICT` to preserve provenance and audit history. Document versions and chunks have uniqueness constraints for content hashes/ordinals. Retrieval eligibility is indexed on active, approved, eligible versions.

## Licensing gate

The gate is enforced in three layers:

1. SQLAlchemy model constraints require evidence URL/review date for eligible source/version rows and require approved, active, non-synthetic version state.
2. The Alembic migration adds deferred PostgreSQL constraint triggers. An eligible version must have an approved parent Source and an approved `LicenseEvidence` row for that exact version. The migration also adds an append-only trigger that rejects updates/deletes to evidence history.
3. `SqlAlchemyDocumentRepository` checks the same conditions before allowing ingestion eligibility or listing retrieval versions.

Source recommendation or parent-source approval never authorizes a child document version. Unknown, restricted, missing, synthetic, or incomplete rights data fails closed.

## Embeddings and pgvector

The embedding model and final dimension remain provisional under D-011. `Embedding.vector` and the migration use unbounded `Vector()`; the separate positive `dimensions` column records the actual provider dimension when selected. No final dimension such as 1536 was invented or asserted.

## Alembic migration

- Revision: `0001_initial_schema`
- Upgrade creates the pgvector extension, Stage 4 tables, indexes, foreign keys, checks, rights gate functions, and deferred triggers.
- Downgrade removes triggers/functions, tables/indexes, and the vector extension in dependency order.
- No real source data is seeded.

## Tests and validation

Executed successfully:

- Source catalog: `python -m pytest nutrition-knowledge-assistant/tests/test_source_catalog.py -q` → 4 passed.
- Backend suite: `backend/.venv/Scripts/python.exe -m pytest backend/tests -q` → 9 passed at the final model/migration/repository/config checkpoint.
- Ruff: `backend/.venv/Scripts/ruff.exe check app alembic tests` → passed.
- Alembic offline upgrade SQL: generated successfully and contains `CREATE EXTENSION`, license gate triggers, and migration DDL.
- Alembic offline downgrade SQL: generated successfully and contains trigger/function cleanup and `DROP EXTENSION`.
- `git diff --check` passed before the persistence commit.

Not executed:

- `docker compose config` and clean PostgreSQL upgrade/downgrade: Docker/Podman/psql are unavailable in the current environment. The deployment guide records this limitation. Do not claim a clean PostgreSQL migration passed until CI or an operator machine runs it against a disposable database.

## Commit history

- `f6b7eae docs(nutrition): define rights-aware source catalog`
- `7b67d0d feat(nutrition): add provenance persistence schema`
- `5dcdd98 feat(nutrition): enforce source ingestion eligibility`

Push of the Stage 4 commits is still pending final diff review and user-authorized normal push in the current feature branch.

## Known limitations and next work

- Full ingestion pipeline is not implemented.
- No API, retrieval, generation, frontend, or production deployment is implemented.
- Real source rights remain unresolved; candidate URLs are not permissions.
- PostgreSQL trigger behavior needs a disposable PostgreSQL execution test.
- Migration and ORM schema are maintained manually together; future schema changes must add migration/schema consistency tests.
- `DocumentVersion` eligibility constraints cannot alone query another table; PostgreSQL deferred triggers and repository checks provide the cross-table enforcement.

## Next Agent Handoff

Agent 05 may begin ingestion implementation only after consuming the metadata standard, ingestion interface, repository contracts, and rights gate. Agent 04/infra follow-up must run Compose against a clean disposable PostgreSQL instance, apply `alembic upgrade head`, verify tables/triggers, and run `alembic downgrade 0001_initial_schema:base` before deployment claims are made.
