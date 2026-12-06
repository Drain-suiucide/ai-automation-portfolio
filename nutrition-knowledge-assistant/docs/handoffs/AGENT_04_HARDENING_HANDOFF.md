# Agent 04 Hardening Handoff — Persistence & Licensing

**Date:** 2026-12-02
**Status:** Stage 4.1 implementation complete locally; PostgreSQL integration validation is delegated to GitHub Actions.

## Problems found and resolved

1. Repository accepted any historical `approved_for_kb` evidence. It now orders evidence by `reviewed_at DESC, license_evidence_id DESC` and evaluates only the latest decision. A later `restricted` or `forbidden` decision revokes access.
2. `permitted_operations` was unused. The required set is now explicitly `store`, `normalize`, `embed`, `retrieve`, `cite`; missing any operation blocks ingestion/retrieval.
3. Synthetic source/version consistency was incomplete. Model checks and migration checks reject eligible synthetic sources/versions and inconsistent `source_kind` values.
4. DocumentVersion and Chunk provenance could be mutated. Migration 0002 adds PostgreSQL triggers protecting version identity/content/provenance and chunk identity/text/hash/ordinal. Lifecycle flags and rights review records remain changeable through their intended paths.
5. IngestionJob could pair a Source with a DocumentVersion from another Source. Migration 0002 adds a cross-source trigger.
6. Migration 0001 unconditionally dropped the pgvector extension on downgrade. Stage 4.1 does not modify 0001; migration 0002 downgrade does not drop the extension.
7. There was no real PostgreSQL CI validation. Added a workflow with PostgreSQL 16 + pgvector that upgrades, runs integration tests, downgrades, verifies removal, and upgrades again.

## Rule alignment

- Latest evidence order is identical in repository SQLAlchemy queries and PostgreSQL trigger SQL.
- Version-level `license_evidence_url` must match the latest evidence `evidence_uri`.
- Source approval does not replace version-level approval.
- Latest evidence must be `approved_for_kb` and contain every required permitted operation.
- Synthetic fixtures never become retrieval eligible.
- No mutable “current approval” flag was added to replace append-only evidence history.

## New migration

`backend/alembic/versions/0002_persistence_rights_hardening.py`

`down_revision = 0001_initial_schema`.

Adds:

- synthetic consistency constraints;
- latest-evidence index;
- latest rights decision helper and deferred rights gate triggers;
- immutable DocumentVersion provenance trigger;
- immutable Chunk provenance/content trigger;
- cross-source IngestionJob trigger.

Downgrade removes only objects introduced by 0002. It does not drop `vector`.

## PostgreSQL integration

Added:

- `backend/tests/integration/test_postgres_hardening.py`
- `.github/workflows/nutrition-knowledge-assistant.yml`

CI provisions `pgvector/pgvector:pg16`, runs `alembic upgrade head`, tests extension/tables/triggers, latest decision revocation, permitted operations, synthetic blocking, provenance immutability, evidence immutability, cross-source jobs, and vector dimension behavior, then runs downgrade and re-upgrade.

The local environment has no Docker, Podman, psql, or pg_isready, so PostgreSQL integration has not been claimed locally. The workflow must pass before Agent 05 relies on production-like persistence.

## Local validation

- Full backend unit suite: 24 passed.
- Ruff: passed.
- Source catalog tests: passed before hardening changes and remain part of the full project suite.
- Offline migration generation: previously passed for upgrade/downgrade; 0002 must be validated in CI because its triggers require PostgreSQL.

## Contract consistency

`license_evidence_url` is now the canonical field in catalog JSON, metadata standard, ORM, repository, and migration. `license_reviewed_at`, `last_reviewed_at`, `next_review_at`, `canonical_url`, and license status values remain aligned across layers.

## Remaining blockers for Agent 05

- GitHub Actions PostgreSQL job must pass.
- Real source rights must be reviewed per document/version.
- Ingestion must call repository eligibility checks and persist a matching LicenseEvidence record in the same transaction before activating a version.
- No real WHO/USDA materials may be ingested until rights evidence is approved.

Agent 05 must not implement around the triggers or use direct SQL that bypasses the repository contract.
