# Data Model — Nutrition Knowledge Assistant

**Status:** Active (Stage 3)
**Owner:** Agent 02
**Last updated:** 2026-11-18
**Note:** Stage 4 persistence implementation exists under `backend/`; this document remains the conceptual contract for the implemented schema.

---

## 1. ER overview

```mermaid
erDiagram
  SOURCE ||--o{ DOCUMENT : registers
  DOCUMENT ||--o{ DOCUMENT_VERSION : versions
  DOCUMENT_VERSION ||--o{ CHUNK : contains
  CHUNK ||--|| EMBEDDING : has
  SOURCE ||--o{ INGESTION_JOB : triggers
  DOCUMENT_VERSION ||--o{ INGESTION_JOB : produces
  QUERY ||--o{ RETRIEVAL_RESULT : yields
  CHUNK ||--o{ RETRIEVAL_RESULT : ranked
  QUERY ||--o{ EVIDENCE : selects
  CHUNK ||--o{ EVIDENCE : references
  QUERY ||--o{ GENERATED_CLAIM : drafts
  GENERATED_CLAIM ||--o{ CITATION : cites
  CHUNK ||--o{ CITATION : target
  DOCUMENT_VERSION ||--o{ CITATION : version
  QUERY ||--o{ SAFETY_DECISION : decides
  QUERY ||--o{ AUDIT_EVENT : audits
  EVALUATION_RUN ||--o{ EVALUATION_RESULT : contains
  QUERY ||--o| FEEDBACK_EVENT : feedback
```

---

## 2. Entity catalog

### 2.1 Source

| Field | Notes |
|-------|-------|
| **PK** | `source_id` (UUID) |
| Attributes | `name`, `authority` (e.g., WHO, USDA, other), `jurisdiction`, `canonical_url`, `license_spdx`, `license_status` (`approved_for_kb`\|`forbidden`\|`unknown`), `license_notes`, `created_at` |
| Relationships | 1→N Document |
| Uniqueness | `canonical_url` unique when present |
| Lifecycle | Created by operator/Agent 03 catalog; rarely deleted |
| Versioning | Source is stable; content versions live under DocumentVersion |
| Persistence | Persistent |
| Sensitivity | Public metadata |

Source-level `license_status`, `license_evidence_url`, `license_reviewed_at`, `recommended`, and `ingestion_eligible` are separate fields. Source eligibility is an additional guard only; it does not authorize a DocumentVersion automatically. Database checks require evidence URL and review timestamp whenever source-level eligibility is true.

### 2.2 Document

| Field | Notes |
|-------|-------|
| **PK** | `document_id` (UUID) |
| Attributes | `source_id`, `title`, `doc_type` (`guideline`\|`publication`\|`fixture`), `language` (default `en`), `created_at` |
| Relationships | N←1 Source; 1→N DocumentVersion |
| Uniqueness | (`source_id`, `title`) soft-unique recommended |
| Lifecycle | Logical work identity across versions |
| Persistence | Persistent |

### 2.3a LicenseEvidence

| Field | Notes |
|-------|-------|
| **PK** | `license_evidence_id` (UUID) |
| Attributes | `document_version_id`, `evidence_uri`, `evidence_type`, `rights_holder`, `permitted_operations` (JSON), `reviewer_role`, `reviewed_at`, `review_outcome`, `decision_notes`, `created_at` |
| Relationships | N←1 DocumentVersion |
| Lifecycle | Append-only historical rights evidence; never overwrite a prior review |
| Constraints | `document_version_id` is required; outcome is controlled; version eligibility still requires item-level fields and repository verification |
| Persistence | Persistent |

### 2.3 DocumentVersion

| Field | Notes |
|-------|-------|
| **PK** | `document_version_id` (UUID) |
| Attributes | `document_id`, `version_label`, `published_at` (nullable), `retrieved_at`, `version_url`, `content_hash`, item-level `license_status`, `license_evidence_url`, `license_reviewed_at`, `reviewer_role`, `ingestion_eligible`, `eligibility_reason`, `is_outdated`, `is_active`, `synthetic_fixture`, `approval_status` (`approved`\|`pending`\|`rejected`), `population_tags`/`topic_tags` (JSON arrays), `raw_uri` (path in `data/`), `created_at` |
| Relationships | N←1 Document; 1→N Chunk |
| Uniqueness | (`document_id`, `content_hash`) unique; (`document_id`, `version_label`) unique |
| Lifecycle | Immutable bytes after approve; deactivate instead of mutate |
| Versioning | Core versioning entity |
| Persistence | Persistent |
| Retention | Keep for audit even if inactive |

Database eligibility is fail-closed: an eligible version must be approved, active, non-synthetic, `license_status=approved_for_kb`, and carry its own non-null evidence URL and review timestamp. `LicenseEvidence` rows preserve append-only version-specific rights reviews; a Source approval does not satisfy this requirement.

### 2.4 Chunk

| Field | Notes |
|-------|-------|
| **PK** | `chunk_id` (UUID) |
| Attributes | `document_version_id`, `ordinal`, `text`, `token_count`, `content_hash`, `char_start`, `char_end` (optional) |
| Relationships | N←1 DocumentVersion; 1→1 Embedding |
| Uniqueness | (`document_version_id`, `ordinal`) unique; (`document_version_id`, `content_hash`) unique |
| Lifecycle | Immutable with version |
| Persistence | Persistent |

### 2.5 Embedding

| Field | Notes |
|-------|-------|
| **PK** | `chunk_id` (UUID, FK) |
| Attributes | `model_id`, `dimensions`, `vector` (pgvector), `created_at` |
| Uniqueness | One embedding per chunk per model in MVP (PK chunk_id); multi-model later needs composite key |
| Dimension policy | Vector dimension remains runtime/provider-configured and provisional under D-011; the initial migration uses unbounded pgvector `Vector()` rather than asserting an unapproved final dimension |
| Persistence | Persistent |
| Sensitivity | Non-secret |

### 2.6 IngestionJob

| Field | Notes |
|-------|-------|
| **PK** | `ingestion_job_id` (UUID) |
| Attributes | `source_id`, `document_version_id` (nullable until created), `status` (`queued`\|`running`\|`succeeded`\|`failed`), `stage`, `error_code`, `error_message_safe`, `created_at`, `finished_at` |
| Lifecycle | Append-only history |
| Persistence | Persistent |

### 2.7 Query

| Field | Notes |
|-------|-------|
| **PK** | `query_id` (UUID) |
| Attributes | `request_id`, `question_text`, `language`, `status` (terminal outcome enum), `disclaimer_shown`, `heightened_disclaimer`, `coverage_json`, `conflicts_json`, `answer_text`, `model_ids_json`, `latency_ms`, `token_usage_json`, `created_at` |
| Relationships | SafetyDecision, RetrievalResult, Evidence, GeneratedClaim, Feedback |
| Persistence | Persistent (demo retention; see open questions) |
| Sensitivity | May contain health-related free text — treat as sensitive; minimize retention in shared envs |

### 2.8 RetrievalResult

| Field | Notes |
|-------|-------|
| **PK** | (`query_id`, `chunk_id`) |
| Attributes | `relevance_score`, `rank`, `score_type`=`retrieval_relevance` |
| Persistence | Persistent recommended for audit/eval; may be ephemeral if cost dictates (prefer persist MVP) |

### 2.9 Evidence

| Field | Notes |
|-------|-------|
| **PK** | (`query_id`, `chunk_id`) |
| Attributes | `selected`, `outdated_disclosed`, `authority`, `notes` |
| Meaning | Subset of retrieval selected for context |
| Persistence | Persistent for audit |

### 2.10 GeneratedClaim

| Field | Notes |
|-------|-------|
| **PK** | `claim_id` (UUID) |
| Attributes | `query_id`, `ordinal`, `claim_text`, `validation_status` (`valid`\|`rejected`) |
| Persistence | Persistent |

### 2.11 Citation

| Field | Notes |
|-------|-------|
| **PK** | `citation_id` (UUID) |
| Attributes | `claim_id`, `chunk_id`, `document_version_id`, `validity_passed` (bool) |
| Constraints | FK chunk + version must exist; version must own chunk |
| Persistence | Persistent |
| Note | Support score **not** stored as truth; optional eval-only fields elsewhere |

### 2.12 EvaluationRun / EvaluationResult

| Entity | PK | Attributes |
|--------|-----|------------|
| EvaluationRun | `evaluation_run_id` | `suite_name`, `started_at`, `finished_at`, `git_sha`, `config_json` |
| EvaluationResult | `evaluation_result_id` | `evaluation_run_id`, `case_id`, `metric_name`, `metric_value`, `passed`, `details_json` |

Persistent; reports may also be files under `evaluation/results/`.

### 2.13 SafetyDecision

| Field | Notes |
|-------|-------|
| **PK** | `safety_decision_id` (UUID) |
| Attributes | `query_id`, `phase` (`pre`\|`post`), `categories` (JSON), `risk_level`, `decision` (`allow`\|`refuse`\|`allow_with_heightened_disclaimer`), `rationale_code`, `message_key`, `created_at` |
| Persistence | Persistent |
| Sensitivity | Rationale codes preferred over storing full user text duplicates |

### 2.14 AuditEvent

| Field | Notes |
|-------|-------|
| **PK** | `audit_event_id` (UUID) |
| Attributes | `query_id` (nullable), `ingestion_job_id` (nullable), `event_type`, `payload_json` (sanitized), `created_at` |
| Persistence | Persistent |
| Must not contain | API keys, raw credentials |

### 2.15 FeedbackEvent (Should)

| Field | Notes |
|-------|-------|
| **PK** | `feedback_id` (UUID) |
| Attributes | `query_id`, `rating` (`helpful`\|`not_helpful`), `reason_code` (optional), `created_at` |
| Persistence | Persistent |

---

## 3. Cross-cutting constraints

1. Chunk always belongs to exactly one DocumentVersion.
2. Citation validity requires Chunk.document_version_id == Citation.document_version_id.
3. Only `approval_status=approved` AND `is_active=true` versions participate in default retrieval.
4. `is_outdated` does not imply inactive.
5. Query.status ∈ {`answered`,`answered_with_conflicts`,`insufficient_evidence`,`refused_safety`,`error`}.
6. No orphan embeddings.

---

## 4. Temporary vs persistent

| Temporary (in-memory / request) | Persistent |
|---------------------------------|------------|
| GenerationContext / prompts | All entities in §2 |
| Raw OpenAI responses (optional log redacted) | Sanitized token counts on Query |
| Unselected ANN hits (optional) | Prefer persist RetrievalResult |

---

## 5. Privacy & retention (architectural stance)

- Prefer not to require user accounts (FR-035).
- Query text may be sensitive: retain for demo/eval; document wipe procedures for shared hosts (open question AQ-07).
- Never store secrets in DB.
