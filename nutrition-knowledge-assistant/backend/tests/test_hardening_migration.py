from pathlib import Path

MIGRATION_0002 = (
    Path(__file__).parents[1] / "alembic" / "versions" / "0002_persistence_rights_hardening.py"
)
MIGRATION_0003 = (
    Path(__file__).parents[1] / "alembic" / "versions" / "0003_license_evidence_jsonb_sequence.py"
)
MIGRATION_0004 = (
    Path(__file__).parents[1] / "alembic" / "versions" / "0004_revocation_write_path.py"
)


def test_initial_rights_migration_uses_json_compatible_operation_helper() -> None:
    text = MIGRATION_0002.read_text(encoding="utf-8")

    assert "license_operations_satisfy_json(p_operations json)" in text
    assert "jsonb_typeof(operation_value)" in text
    assert "jsonb_array_elements(operation_value)" in text
    assert "license_operations_satisfy_json(latest.permitted_operations)" in text
    assert "latest.permitted_operations ?&" not in text


def test_initial_rights_migration_downgrade_removes_helper_after_dependents() -> None:
    text = MIGRATION_0002.read_text(encoding="utf-8")
    downgrade = text.split("def downgrade()", maxsplit=1)[1]

    assert "DROP FUNCTION IF EXISTS license_operations_satisfy_json(json)" in downgrade
    latest_drop = downgrade.index("DROP FUNCTION IF EXISTS latest_license_evidence_is_eligible")
    helper_drop = downgrade.index("DROP FUNCTION IF EXISTS license_operations_satisfy_json")
    assert latest_drop < helper_drop


def test_hardening_migration_has_latest_rights_and_immutability_triggers() -> None:
    text = MIGRATION_0002.read_text(encoding="utf-8")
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
    text = MIGRATION_0002.read_text(encoding="utf-8")
    downgrade = text.split("def downgrade()", maxsplit=1)[1]
    assert "DROP EXTENSION" not in downgrade


def test_rights_gate_is_explicitly_fail_closed_for_missing_latest_evidence() -> None:
    text = MIGRATION_0002.read_text(encoding="utf-8")

    assert "latest.review_outcome IS DISTINCT FROM 'approved_for_kb'" in text
    assert "latest.permitted_operations IS NULL" in text
    assert "latest IS NULL" in text


def test_required_operations_are_explicit_in_migration() -> None:
    text = MIGRATION_0002.read_text(encoding="utf-8")
    for operation in ("store", "normalize", "embed", "retrieve", "cite"):
        assert operation in text


def test_migration_converts_operations_to_jsonb_and_adds_sequence() -> None:
    text = MIGRATION_0003.read_text(encoding="utf-8")

    assert "JSONB" in text
    assert "decision_sequence" in text
    assert "Identity" in text
    assert "uq_license_evidence_document_version_decision_sequence" in text
    assert "ORDER BY le.decision_sequence DESC" in text


def test_migration_validates_operation_array_shape_and_items() -> None:
    text = MIGRATION_0003.read_text(encoding="utf-8")

    assert "jsonb_typeof(p_operations)" in text
    assert "jsonb_array_elements" in text
    assert "IS DISTINCT FROM 'string'" in text
    assert "license_operations_satisfy" in text


def test_migration_downgrade_preserves_vector_extension_and_0002_function() -> None:
    text = MIGRATION_0003.read_text(encoding="utf-8")

    downgrade = text.split("def downgrade()", maxsplit=1)[1]
    assert "DROP EXTENSION" not in downgrade
    assert "DROP FUNCTION IF EXISTS enforce_hardened_rights_gate()" not in downgrade
    assert "CREATE OR REPLACE FUNCTION enforce_hardened_rights_gate()" in downgrade


def test_revocation_migration_separates_evidence_write_and_version_validation() -> None:
    text = MIGRATION_0004.read_text(encoding="utf-8")

    assert "DROP TRIGGER IF EXISTS enforce_hardened_rights_gate_evidence" in text
    assert "revoke_ineligible_version_after_evidence_change" in text
    assert "UPDATE document_versions" in text
    assert "ingestion_eligible = false" in text
    assert "CREATE CONSTRAINT TRIGGER enforce_hardened_rights_gate_version" not in text
    assert "CREATE CONSTRAINT TRIGGER enforce_hardened_rights_gate_evidence" in text.split(
        "def downgrade()", maxsplit=1
    )[1]
