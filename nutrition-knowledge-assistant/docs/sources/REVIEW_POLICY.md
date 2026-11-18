# Source Review and Ingestion Eligibility Policy

**Owner:** Agent 03 — Knowledge Sources
**Status:** Stage 4 policy; no external source is currently approved.

## Review stages

1. **Candidate registration:** record organization, authority, jurisdiction, official entry URL, purpose, and `recommended`. Default rights status is `unknown`; ingestion is blocked.
2. **Item identification:** identify the exact document, edition/version, publisher/rights holder, URL, date, and any third-party material. Parent-source records are not a substitute.
3. **Rights review:** retain a rights evidence reference and record the permitted operations relevant to this product: retrieval/acquisition, persistent storage, normalization, chunking, embedding/vector storage, citation excerpt display, and redistribution. A permission for one operation does not imply the others.
4. **Editorial review:** validate authority, scope, population, jurisdiction, date, corrections/retractions, provenance, integrity, attribution, and update policy.
5. **Eligibility decision:** set material-level `ingestion_eligible=true` only when explicit evidence supports the intended operations and required metadata is complete. Otherwise leave false and record a reason.
6. **Periodic review:** re-check license and freshness on the cadence documented in the source catalog and whenever a material, rights notice, intended use, or publisher status changes.

## Fail-closed rules

- `unknown`, `review_required`, null evidence, conflicting terms, or missing reviewer decision => not eligible.
- Public access, government affiliation, search-index presence, Open Access label, or an HTTP-accessible URL alone => not eligible.
- A Source-level approval does not authorize a specific Document or DocumentVersion.
- An approval for full-text reading does not automatically authorize copying, database storage, embeddings, excerpt display, or redistribution.
- If third-party content is present and not separately cleared or excluded, quarantine/reject the affected material.
- Synthetic fixtures are allowed only in explicitly isolated test/evaluation paths; production ingestion rejects them.
- If rights are withdrawn or become unclear, mark the version blocked/inactive, preserve audit history, and stop future retrieval/use according to counsel/operator guidance.

## Rejection and quarantine criteria

Reject or quarantine when rights cannot be verified; provenance/version identity is incomplete; content is corrupt or not reviewable; attribution/notice requirements cannot be met; content is materially outdated, corrected, retracted, or withdrawn without a clear safe-use policy; third-party components are unresolved; or a production ingest request targets a synthetic fixture.

A rejected decision remains auditable. Do not overwrite or delete a previous license review record; append a new evidence/decision record with timestamp and reviewer role.

## Authority hierarchy and disagreement

Rank evidence for the question, not the institution in the abstract. Prefer current guidance from an authority with relevant jurisdiction and population scope for guideline questions. Prefer systematic reviews/consensus for synthesis and primary studies for narrow findings. Use source date, methods, scope, and correction/retraction state as metadata. Present unresolved disagreements separately with citations; do not automatically select, merge, or average recommendations.

## Freshness review

- Official population guidelines: scheduled review every six months and on a publisher update notice.
- Rapidly changing or safety-sensitive public-health material: scheduled review every three months and on a publisher notice.
- Research publications: check correction/retraction status before initial use and before each curated release.
- License status: review at least annually for active material and immediately after any terms, rights-holder, content, or intended-use change.

These cadences are operator proposals, not proof that a candidate was checked. Record actual review timestamps and source evidence.

## Audit trail requirements

Record who (role), when, what specific material/version, what evidence, what operations were reviewed, decision outcome, rationale, and any required notices/retention. Eligibility changes must be traceable to the exact version and evidence record. Never fabricate rights evidence or reviewer approval.
