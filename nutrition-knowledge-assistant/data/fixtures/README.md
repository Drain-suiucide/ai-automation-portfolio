# Synthetic-only fixtures

This directory contains synthetic test data only. It is not a repository for copied excerpts from WHO, USDA, NIH, CDC, FDA, journals, or other third parties.

`synthetic_sources.json` is intentionally isolated from real-source catalog entries and marks every record `synthetic_fixture: true`, `authority: SYNTHETIC_DEMO`, and `ingestion_eligible: false`. Runtime ingestion must reject these records regardless of their fixture-local license metadata.

Synthetic fixtures are not evidence of source licensing, scientific claims, or real authority positions. Do not present them as genuine public-health guidance in UI, citations, demos, or evaluation reports.
