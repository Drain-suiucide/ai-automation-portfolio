# Source and Document Metadata Standard

**Owner:** Agent 03 — Knowledge Sources
**Status:** Contract for Stage 4; material rights must be reviewed before ingestion.

## Source record (stable organization/source identity)

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `source_id` | stable string or UUID | yes | Stable registry identity; does not imply rights |
| `name` | string | yes | Human-readable source/authority name |
| `authority` | string | yes | Publisher/authority label, e.g. WHO; candidate status is explicit |
| `jurisdiction` | string | yes | Geographic/legal applicability or `varies`/`international` |
| `canonical_url` | HTTPS URL | yes | Stable official entry point, not necessarily the acquired document URL |
| `recommended` | boolean | yes | Curator recommendation for possible use; not eligibility |
| `license_status` | enum | yes | `unknown`, `review_required`, `approved_for_kb`, `restricted`, `forbidden` |
| `license_evidence_url` | URI/string/null | yes | Pointer to retained legal evidence; null until reviewed |
| `license_reviewed_at` | timestamp/null | yes | Review time, not an inferred timestamp |
| `reviewer_role` | string/null | yes | Role of reviewer; no invented personal identity |
| `ingestion_eligible` | boolean | yes | Source-level coarse gate; must be false unless license approved; never sufficient by itself |
| `eligibility_reason` | string | yes | Explicit reason for allowed/blocked state |
| `retrieval_priority` | controlled label | yes | Topic/jurisdiction-specific preference; not truth confidence |
| `last_reviewed_at` | date | yes | Source registry review date |
| `next_review_at` | date | yes | Scheduled review date |
| `source_kind` | enum | yes | Official guidance, reference, journal discovery, fixture, etc. |
| `notes` | string | no | Scope, attribution, legal limitations |

Source-level license status is descriptive metadata and an additional guard. It must never automatically authorize a DocumentVersion.

## Document and DocumentVersion records

Each logical document belongs to exactly one Source; each immutable DocumentVersion belongs to exactly one Document. For each exact version, retain:

- `document_id`, `document_version_id`, title, document type, language;
- publication/version label and date where supplied by the publisher;
- exact `version_url`, `canonical_url`, and `retrieved_at` where retrieval is authorized;
- `content_hash` (SHA-256 over the normalized authorized content) and extraction/normalization tool version;
- jurisdiction, population tags, topic tags, and document status (`active`, `outdated`, `superseded`, `withdrawn`, `rejected`);
- material-specific `license_status`, `ingestion_eligible`, `eligibility_reason`, and eligibility decision timestamp;
- immutable `LicenseEvidence` record linked to this DocumentVersion, containing evidence type, URI or internal reference, rights holder/publisher, relevant terms/notice excerpt or decision reference, permitted operations (store, normalize, embed, excerpt/display, redistribute), reviewer role, reviewed timestamp, and review outcome;
- attribution requirements, required notices, and retention/removal conditions.

Do not store a document version's license-evidence text as a mutable field that can be overwritten without history. A new legal review creates a new append-only evidence record/decision event; a rights-status correction must preserve the former outcome and timestamp in audit history.

## Eligibility rule (normative)

For a real document version, `ingestion_eligible=true` only if all of these are true:

1. Its own license evidence record resolves and is reviewed for the exact material/version.
2. The outcome is `approved_for_kb` for the intended activities (acquire, store, normalize, embed, retrieve, and show excerpts/citations as applicable).
3. Required provenance, attribution, publication/version identity, and content integrity fields are complete.
4. The version is not synthetic, withdrawn, rejected, or otherwise blocked.
5. The source-level gate is also not `unknown`, `restricted`, or `forbidden`.

Missing, conflicting, stale, or ambiguous evidence means fail-closed (`ingestion_eligible=false`). Parent Source approval never propagates as document permission. No general application ingestion pipeline is part of this stage; the persistence repository must refuse ineligible version creation/storage.

Synthetic fixtures use `source_kind=synthetic_fixture`, `authority=SYNTHETIC_DEMO`, `synthetic_fixture=true`, and production `ingestion_eligible=false`. Their internal test use is not evidence of any real publisher's license.

## Versioning and identifiers

- IDs are stable UUIDs for persisted entities; fixture IDs may be stable test strings before persistence.
- A logical document may have multiple versions; a version's content/provenance/rights evidence is append-only after approval.
- Use unique `(document_id, content_hash)` for content idempotency and unique `(document_id, version_label)` when labels are present.
- A rights review or permission change is represented by a new LicenseEvidence record and audit event; it does not rewrite prior evidence.
- Reacquiring changed bytes yields a new DocumentVersion; never mutate chunk/citation identity in place.

## Privacy and security

- Store only licensing evidence necessary for audit; avoid personal data. Use role identifiers, not reviewer personal details, unless separately required.
- Never store credentials, API keys, or provider secrets in source/document metadata.
- Restrict access to license evidence artifacts according to applicable project controls; metadata should not expose private correspondence publicly.
