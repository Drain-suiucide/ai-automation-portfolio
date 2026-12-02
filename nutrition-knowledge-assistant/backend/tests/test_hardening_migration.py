from pathlib import Path

MIGRATION = (
    Path(__file__).parents[1] / "alembic" / "versions" / "0002_persistence_rights_hardening.py"
)


def test_hardening_migration_has_latest_rights_and_immutability_triggers() -> None:
    text = MIGRATION.read_text(encoding="utf-8")
    for marker in (
        "latest_license_evidence_is_eligible",
        "enforce_hardened_rights_gate",
        "prevent_document_version_provenance_mutation",
        "prevent_chunk_content_mutation",
        "enforce_job_source_matches_version",
        "enforce_embedding_dimension_matches_vector",
    ):
        assert marker in text


def test_hardening_downgrade_does_not_drop_vector_extension() -> None:
    text = MIGRATION.read_text(encoding="utf-8")
    downgrade = text.split("def downgrade()", maxsplit=1)[1]
    assert "DROP EXTENSION" not in downgrade


def test_rights_gate_is_explicitly_fail_closed_for_missing_latest_evidence() -> None:
    text = MIGRATION.read_text(encoding="utf-8")

    assert "latest.review_outcome IS DISTINCT FROM 'approved_for_kb'" in text
    assert "latest.permitted_operations IS NULL" in text
    assert "latest IS NULL" in text


def test_required_operations_are_explicit_in_migration() -> None:
    text = MIGRATION.read_text(encoding="utf-8")
    for operation in ("store", "normalize", "embed", "retrieve", "cite"):
        assert operation in text
