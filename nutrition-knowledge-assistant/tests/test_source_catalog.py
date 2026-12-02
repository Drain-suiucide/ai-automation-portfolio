from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = PROJECT_ROOT / "data" / "sources" / "catalog.json"
FIXTURE_PATH = PROJECT_ROOT / "data" / "fixtures" / "synthetic_sources.json"
REQUIRED_SOURCE_FIELDS = {
    "source_id",
    "name",
    "authority",
    "jurisdiction",
    "canonical_url",
    "license_status",
    "license_evidence_url",
    "license_reviewed_at",
    "reviewer_role",
    "recommended",
    "ingestion_eligible",
    "eligibility_reason",
    "retrieval_priority",
    "last_reviewed_at",
    "next_review_at",
}


def is_valid_evidence_reference(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"https", "http", "internal"} and bool(
        parsed.path or parsed.netloc
    )


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_who_and_usda_are_candidates_not_ingestion_eligible() -> None:
    catalog = load_json(CATALOG_PATH)
    by_authority = {entry["authority"]: entry for entry in catalog["sources"]}

    for authority in ("WHO", "USDA"):
        source = by_authority[authority]
        assert source["recommended"] is True
        assert source["license_status"] == "unknown"
        assert source["ingestion_eligible"] is False


def test_each_catalog_entry_has_provenance_and_review_metadata() -> None:
    catalog = load_json(CATALOG_PATH)

    assert catalog["sources"]
    for source in catalog["sources"]:
        assert REQUIRED_SOURCE_FIELDS <= source.keys()
        assert "license_evidence_uri" not in source
        evidence_url = source["license_evidence_url"]
        assert evidence_url is None or is_valid_evidence_reference(evidence_url)
        assert source["source_id"]
        assert source["canonical_url"].startswith("https://")
        assert source["last_reviewed_at"]
        assert source["next_review_at"]
        assert source["eligibility_reason"]


def test_catalog_never_equates_unapproved_license_with_eligibility() -> None:
    catalog = load_json(CATALOG_PATH)

    for source in catalog["sources"]:
        if source["license_status"] != "approved_for_kb":
            assert source["ingestion_eligible"] is False


def test_synthetic_material_is_explicitly_not_live_source_content() -> None:
    fixture_set = load_json(FIXTURE_PATH)

    assert fixture_set["synthetic_fixture"] is True
    assert fixture_set["not_for_production_ingestion"] is True
    for item in fixture_set["documents"]:
        assert item["synthetic_fixture"] is True
        assert item["authority"] == "SYNTHETIC_DEMO"
        assert item["source_type"] == "synthetic_fixture"
        assert item["license_status"] == "approved_for_kb"
        assert item["ingestion_eligible"] is False
