# Initial Nutrition Source Catalog

**Status:** Candidate inventory only — no real external content has been acquired or licensed by this catalog.
**Owner:** Agent 03 — Knowledge Sources
**Last reviewed:** 2026-11-18

## Scope and safety rule

This catalog identifies places a curator may evaluate for future use. It is not a claim that all material hosted by an authority is public domain, reusable, or licensed for storage, embedding, redistribution, or display.

Three states are deliberately separate:

1. **Recommended candidate** — likely relevant and authoritative for a question domain.
2. **License reviewed** — rights evidence has been recorded for a particular item and intended processing/use.
3. **Ingestion eligible** — that specific document version has passed rights, provenance, content, and format review.

No source in the initial catalog is license-cleared. WHO, USDA, NIH ODS, CDC, FDA, and bibliographic indexes all have `license_status=unknown` and `ingestion_eligible=false`. Ingestion requires explicit approval for the exact material/version; parent-source status never grants permission to child documents.

Machine-readable inventory: `data/sources/catalog.json`. Metadata requirements: `SOURCE_METADATA_STANDARD.md`. Review procedure: `REVIEW_POLICY.md`.

## Candidate inventory

| Candidate | Authority / jurisdiction | Candidate use | Current rights state | Ingestion allowed? |
|---|---|---|---|---|
| WHO healthy diet / nutrition guidance | WHO / international | Global recommendations, where applicable | Unknown; item-level review required | No |
| Dietary Guidelines for Americans | USDA / United States | US population-level dietary guidance | Unknown; item/version and included content review required | No |
| NIH Office of Dietary Supplements fact sheets | NIH ODS / United States | Nutrient and supplement educational reference | Unknown; item-level and third-party content review required | No |
| CDC nutrition / public-health guidance | CDC / United States | Public-health guidance and education | Unknown; material notices and third-party content review required | No |
| FDA nutrition labeling material | FDA / United States | Regulatory definitions and label guidance | Unknown; item-level and third-party content review required | No |
| Peer-reviewed literature discovered through bibliographic indexes | Multiple publishers / varies | Primary studies, reviews, evidence synthesis | Unknown by default; index access is not full-text permission | No |

These are candidates, not a global ranking. Jurisdiction, target population, document type, publication date, and question scope determine relevance. The product must not infer a universal authority winner.

## Evidence hierarchy and conflicts

For general guideline questions, prefer applicable official public-health guidance for the relevant jurisdiction and population. For scientific synthesis, prefer applicable systematic reviews or consensus statements; use primary studies for narrower findings and describe their scope/design limitations when the authorized text supports that description. Secondary explainers are lower-priority discovery aids, not replacements for primary evidence.

This is a retrieval/review preference, not a correctness probability or license rule. When credible sources differ, retain both positions with provenance and disclose the disagreement. Do not silently average recommendations, choose a winner by authority name alone, or convert population guidance into an individual prescription. A curator may record scope differences (jurisdiction, population, date, outcome definition) that explain apparent disagreement without erasing it.

## Initial MVP acquisition recommendation

1. Start with synthetic test fixtures only, permanently marked as synthetic and excluded from production ingestion.
2. For real sources, begin with metadata-only candidate registration.
3. Prioritize one or two specific, current official guideline documents and one rights-cleared open-access review only after item-level rights review.
4. Record exact edition, canonical/version URL, publication date, retrieval date, content hash after authorized acquisition, and rights evidence before any processing.
5. Do not acquire data dumps, crawl sites, or mirror entire publication collections during the MVP.

No real text, PDF, dataset, or article was downloaded for this Stage 4 catalog.

## Freshness and review overview

- Official guidance candidates: check for replacement/withdrawal at least every six months before any scheduled refresh; immediately re-review when the authority announces an update.
- High-change public-health topics or safety-critical notices: review at least quarterly and on change notices.
- Peer-reviewed items: record publication/retraction/correction status at acquisition; check corrections/retractions before each curated release.
- License evidence: re-review on material/version change, license notice change, intended-use change, or at least annually for an actively used source.

These are proposed operations cadences, not claims that the candidate sites were checked on these dates. Agent 03 should adjust cadence based on source update behavior and operator capacity.

## Rejection conditions

Reject or quarantine a material if any of the following apply:

- rights are `unknown`, `forbidden`, ambiguous, or not evidenced for the exact material and intended use;
- source attribution, canonical/version provenance, publication/version identity, or required date cannot be established;
- the material contains third-party assets/text whose rights are not separately resolved;
- terms prohibit required storage, transformation, embedding, excerpt display, or redistribution;
- content is corrupt, empty, unreviewable, or fails content-integrity checks;
- an operator attempts to pass synthetic fixtures into production ingestion;
- a replacement/retraction or rights complaint makes the material unsafe to continue using.

Rejected and superseded records retain audit provenance; do not delete them merely to hide a prior decision.

## References

Candidate entry points (not license conclusions):

- WHO healthy diet topic: https://www.who.int/health-topics/healthy-diet
- USDA Dietary Guidelines: https://www.dietaryguidelines.gov/
- NIH ODS fact sheets: https://ods.od.nih.gov/factsheets/list-all/
- CDC nutrition: https://www.cdc.gov/nutrition/
- FDA nutrition facts label: https://www.fda.gov/food/nutrition-facts-label
- PubMed bibliographic discovery: https://pubmed.ncbi.nlm.nih.gov/
