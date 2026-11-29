# Stage 4 Knowledge Sources and Database Infrastructure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a rights-aware Stage 4 source catalog and a tested PostgreSQL/pgvector persistence foundation without downloading real nutrition corpora or bypassing licensing eligibility.

**Architecture:** Keep the modular-monolith architecture. Agent 03 publishes source metadata, provenance, review, and eligibility rules; Agent 04 persists the existing provenance chain with SQLAlchemy/Alembic and exposes repository contracts. Source permission is an explicit gate: a recommended source, a license-reviewed source, and an ingestion-eligible material are distinct states.

**Tech Stack:** Python 3.11+, SQLAlchemy 2.x, Alembic, PostgreSQL + pgvector, Pydantic, pytest, Ruff, Docker Compose. No Ollama and no fake production fallback.

**Spec:** `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/ARCHITECTURE_OPEN_QUESTIONS.md`, `docs/interfaces/INGESTION_INTERFACE.md`, `docs/DECISIONS.md`, and the approved Stage 4 request.

## Global Constraints

- WHO and USDA are candidates only; do not download real corpora or documents.
- `license_status=unknown` is not permission and must not make material ingestion-eligible.
- Ingestion eligibility remains closed until rights for the specific material are explicitly confirmed.
- Synthetic fixtures must be clearly labeled and must not impersonate live WHO/USDA content.
- Preserve `Source → Document → DocumentVersion → Chunk → Embedding` provenance and immutable version semantics.
- Do not add a nested Git repository, unrelated dependencies, or application/API implementation beyond persistence contracts.
- Never hardcode secrets; Compose uses environment configuration and must not silently use fake production implementations.
- Use the existing Git identity, do not add `Co-Authored-By`, do not amend/rewrite history, and push only after successful validation.

## Review Focus

1. **Unknown or missing license evidence:** source/material must be rejected for ingestion, even when the URL is public. Test in Task 1 and Task 3.
2. **License status/eligibility mismatch:** a reviewed source must not automatically make every document version eligible. Test material-level gate in Task 1 and repository tests in Task 3.
3. **Duplicate and immutable versions:** same content is idempotent; changed content creates a new version; approved versions are not mutated in place. Test in Task 2/3.
4. **Orphan provenance/vector rows:** chunks require exactly one document version and embeddings require an existing chunk. Test FK/constraint behavior in Task 2/3.
5. **Infrastructure secret/config failure:** missing database configuration must fail clearly rather than use a fake database/provider. Test settings/Compose validation in Task 4.

---

### Task 1: Knowledge-source catalog and metadata contract

**Files:**
- Create: `nutrition-knowledge-assistant/docs/sources/SOURCE_CATALOG.md`
- Create: `nutrition-knowledge-assistant/docs/sources/SOURCE_METADATA_STANDARD.md`
- Create: `nutrition-knowledge-assistant/docs/sources/REVIEW_POLICY.md`
- Create: `nutrition-knowledge-assistant/data/sources/catalog.json`
- Create: `nutrition-knowledge-assistant/data/fixtures/README.md`
- Create: `nutrition-knowledge-assistant/data/fixtures/synthetic_sources.json`
- Test: `nutrition-knowledge-assistant/tests/test_source_catalog.py`

**Interfaces:**
- Consumes: `Source`/`DocumentVersion` fields from `docs/DATA_MODEL.md` and `INGESTION_INTERFACE.md`.
- Produces: source metadata fields `source_id`, `name`, `authority`, `jurisdiction`, `canonical_url`, `license_status`, `license_evidence_uri`, `license_reviewed_at`, `reviewer_role`, `recommended`, `ingestion_eligible`, `eligibility_reason`, `retrieval_priority`, `last_reviewed_at`, and `next_review_at`.

- [ ] **Step 1: Write failing catalog validation tests**
  - Assert WHO and USDA entries have `recommended=true` but `ingestion_eligible=false` and `license_status="unknown"` unless explicit evidence exists.
  - Assert every catalog entry includes provenance and review fields.
  - Assert synthetic fixtures are labeled `synthetic_fixture=true` and are not presented as live authority documents.
  - Assert `license_status != approved_for_kb` cannot coexist with `ingestion_eligible=true`.

- [ ] **Step 2: Run `pytest nutrition-knowledge-assistant/tests/test_source_catalog.py -q` and verify failure**

- [ ] **Step 3: Write the catalog and policy documents**
  - Include a realistic candidate set: WHO, USDA Dietary Guidelines, NIH Office of Dietary Supplements, CDC nutrition/public-health pages, FDA nutrition labeling, and peer-reviewed publication indexes as candidates, without asserting blanket ingestion rights.
  - Define source hierarchy as context-dependent: applicable official guidance first for guideline questions, systematic reviews/consensus next, primary studies for narrow findings, secondary explainers last; conflicts remain explicit rather than auto-resolved.
  - Define eligibility as material-specific and evidence-based, with rejection for unknown/forbidden license, missing provenance, unverifiable version, corrupt/empty content, or prohibited redistribution.
  - Add freshness/review cadence by source type without claiming current content was fetched.

- [ ] **Step 4: Implement deterministic catalog validation in `tests/test_source_catalog.py` or a small non-runtime validation helper**
  - Keep it documentation/data validation only; do not create application code prematurely.

- [ ] **Step 5: Run catalog tests and JSON validation; expected PASS**

- [ ] **Step 6: Commit**
  - `git add nutrition-knowledge-assistant/docs/sources nutrition-knowledge-assistant/data/sources nutrition-knowledge-assistant/data/fixtures nutrition-knowledge-assistant/tests/test_source_catalog.py`
  - `git commit -m "docs(nutrition): define rights-aware source catalog"`

### Task 2: Persistence package, settings, and Alembic schema

**Files:**
- Create: `nutrition-knowledge-assistant/backend/pyproject.toml`
- Create: `nutrition-knowledge-assistant/backend/app/__init__.py`
- Create: `nutrition-knowledge-assistant/backend/app/core/config.py`
- Create: `nutrition-knowledge-assistant/backend/app/db/base.py`
- Create: `nutrition-knowledge-assistant/backend/app/db/models.py`
- Create: `nutrition-knowledge-assistant/backend/app/db/session.py`
- Create: `nutrition-knowledge-assistant/backend/alembic.ini`
- Create: `nutrition-knowledge-assistant/backend/alembic/env.py`
- Create: `nutrition-knowledge-assistant/backend/alembic/versions/0001_initial_schema.py`
- Create: `nutrition-knowledge-assistant/backend/tests/test_models.py`

**Interfaces:**
- Consumes: Task 1 source metadata contract and existing conceptual entities.
- Produces: SQLAlchemy models and constraints for `Source`, `Document`, `DocumentVersion`, `Chunk`, `Embedding`, `IngestionJob`, `Query`, `RetrievalResult`, `Evidence`, `GeneratedClaim`, `Citation`, `EvaluationRun`, `EvaluationResult`, `SafetyDecision`, `AuditEvent`, and `FeedbackEvent`.

- [ ] **Step 1: Write failing model/metadata tests**
  - Assert `Source` stores license status separately from `ingestion_eligible`.
  - Assert unique content hash/version constraints and required provenance fields.
  - Assert FK relationships prevent orphan chunks and embeddings.
  - Assert only active/approved versions are representable for default retrieval through explicit fields/indexes.

- [ ] **Step 2: Run model tests and verify failure because persistence package is absent**

- [ ] **Step 3: Implement settings and SQLAlchemy models**
  - Use typed settings sourced from environment; require `DATABASE_URL` for runtime database access.
  - Use PostgreSQL UUIDs, timestamps, JSON fields, and pgvector vector type with configured embedding dimensions rather than silently selecting a provider model.
  - Add indexes for active/approved versions, authority/jurisdiction, content hashes, query status, and retrieval lookup.
  - Model material-specific license evidence and eligibility on `DocumentVersion` in addition to source-level license metadata, so a source recommendation cannot authorize all versions.

- [ ] **Step 4: Generate Alembic revision manually from the models**
  - Enable the pgvector extension in migration SQL.
  - Keep migration deterministic and reversible where practical; no seed of real external content.

- [ ] **Step 5: Run model import, migration script checks, and tests; expected PASS where PostgreSQL is available, otherwise clearly report environment limitation**

- [ ] **Step 6: Commit**
  - `git add nutrition-knowledge-assistant/backend nutrition-knowledge-assistant/backend/tests`
  - `git commit -m "feat(nutrition): add provenance persistence schema"`

### Task 3: Repository contracts and persistence behavior

**Files:**
- Create: `nutrition-knowledge-assistant/backend/app/repositories/contracts.py`
- Create: `nutrition-knowledge-assistant/backend/app/repositories/sqlalchemy.py`
- Create: `nutrition-knowledge-assistant/backend/tests/test_repositories.py`
- Modify: `nutrition-knowledge-assistant/docs/interfaces/INGESTION_INTERFACE.md`
- Modify: `nutrition-knowledge-assistant/docs/DATA_MODEL.md`

**Interfaces:**
- Consumes: Task 2 models/session and Task 1 metadata contract.
- Produces: typed repository protocols for source registration, version eligibility, idempotent document-version creation, chunk/embedding persistence, and retrieval-eligible queries.

Required methods:
- `register_source(source: SourceCreate) -> Source`
- `create_document_version(version: DocumentVersionCreate) -> DocumentVersion`
- `is_ingestion_allowed(version: DocumentVersionCreate) -> bool`
- `store_chunks_and_embeddings(version_id: UUID, items: Sequence[ChunkEmbeddingCreate]) -> int`
- `list_retrieval_versions() -> Sequence[DocumentVersion]`
- `get_chunk(chunk_id: UUID) -> Chunk | None`

- [ ] **Step 1: Write failing repository tests**
  - Unknown source license is rejected.
  - Source-level approved status does not override version-level missing license evidence.
  - Explicitly approved material can pass eligibility only when all required provenance fields are present.
  - Re-ingesting identical `(document_id, content_hash)` is idempotent.
  - Ineligible versions cannot appear in default retrieval listing.
  - Deactivated versions remain stored but are excluded.

- [ ] **Step 2: Run repository tests and verify failure**

- [ ] **Step 3: Implement protocols and SQLAlchemy repository**
  - Raise domain-specific errors for rejected eligibility, duplicate label conflicts, and persistence failures.
  - Enforce the legal gate in repository code, not only in a CLI/documentation layer.
  - Do not generate fake embeddings or silently fall back to SQLite/in-memory storage in production paths.

- [ ] **Step 4: Update interface/data-model docs with material-level license and eligibility fields**

- [ ] **Step 5: Run repository tests against PostgreSQL/pgvector; expected PASS**

- [ ] **Step 6: Commit**
  - `git add nutrition-knowledge-assistant/backend/app/repositories nutrition-knowledge-assistant/backend/tests nutrition-knowledge-assistant/docs/interfaces/INGESTION_INTERFACE.md nutrition-knowledge-assistant/docs/DATA_MODEL.md`
  - `git commit -m "feat(nutrition): enforce source ingestion eligibility"`

### Task 4: Docker Compose and operational configuration

**Files:**
- Create: `nutrition-knowledge-assistant/docker-compose.yml`
- Create: `nutrition-knowledge-assistant/backend/Dockerfile`
- Create: `nutrition-knowledge-assistant/.env.example`
- Create: `nutrition-knowledge-assistant/docs/DEPLOYMENT.md`
- Create: `nutrition-knowledge-assistant/backend/app/db/health.py`
- Create: `nutrition-knowledge-assistant/backend/tests/test_config.py`
- Modify: `nutrition-knowledge-assistant/README.md`

**Interfaces:**
- Consumes: Task 2 settings/session and migration path.
- Produces: PostgreSQL + pgvector local service, health/readiness checks, environment contract, and operator instructions.

- [ ] **Step 1: Write failing settings/Compose contract tests**
  - Missing `DATABASE_URL` fails configuration clearly.
  - `.env.example` contains placeholders only, never secrets.
  - Compose declares pgvector image/service, healthcheck, persistent volume, and migration command/path.

- [ ] **Step 2: Implement Compose, Dockerfile, settings health helper, and deployment docs**
  - Keep API/runtime service minimal; do not implement query endpoints.
  - Do not include OpenAI keys or Langfuse credentials in the image or Compose file.

- [ ] **Step 3: Run `docker compose config` and available health/migration checks; expected valid configuration**

- [ ] **Step 4: Run all Stage 4 tests and Ruff; expected PASS**

- [ ] **Step 5: Review diff and scan for secrets/debug/generated files**

- [ ] **Step 6: Commit and push**
  - `git add ...`
  - `git commit -m "chore(nutrition): add local pgvector infrastructure"`
  - `git push`

### Task 5: Final documentation, traceability, and handoff

**Files:**
- Create: `nutrition-knowledge-assistant/docs/handoffs/AGENT_03_04_HANDOFF.md`
- Modify: `nutrition-knowledge-assistant/docs/REQUIREMENTS_TRACEABILITY.md`
- Modify: `nutrition-knowledge-assistant/docs/ARCHITECTURE_OPEN_QUESTIONS.md`
- Modify: `nutrition-knowledge-assistant/docs/ROADMAP.md`
- Modify: `nutrition-knowledge-assistant/README.md`

**Interfaces:**
- Consumes: outputs from Tasks 1–4.
- Produces: accurate Stage 4 status, requirement mapping, open decisions, test results, commit hashes, push result, and next-agent dependencies.

- [ ] **Step 1: Update traceability for source eligibility, persistence, infrastructure, and tests**
- [ ] **Step 2: Update open questions with unresolved license evidence and provisional embedding/vector dimensions**
- [ ] **Step 3: Mark Stage 4 complete only for actually delivered items; preserve later stages as pending**
- [ ] **Step 4: Write detailed Agent 03/04 handoff with limitations and actual validation output**
- [ ] **Step 5: Run final diff review, `git diff --check`, secret scan, tests, Ruff, and Docker validation**
- [ ] **Step 6: Commit documentation and push normally**

## Known gaps intentionally not implemented in this plan

- No real WHO, USDA, NIH, CDC, or FDA documents are downloaded or ingested.
- No query API, retrieval implementation, generation, safety classifier, frontend, or complete application orchestration is implemented.
- Exact embedding model and vector dimension remain provisional until D-011 is resolved by evaluation.
- Legal approval for any specific external material remains an Agent 03/open-question responsibility.
