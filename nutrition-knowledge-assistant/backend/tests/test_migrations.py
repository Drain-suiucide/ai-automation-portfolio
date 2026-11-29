from pathlib import Path

MIGRATION = Path(__file__).parents[1] / "alembic" / "versions" / "0001_initial_schema.py"


def test_migration_contains_version_level_license_gate_trigger() -> None:
    text = MIGRATION.read_text(encoding="utf-8")

    assert "enforce_document_version_license_gate" in text
    assert "license_evidence" in text
    assert "CREATE CONSTRAINT TRIGGER" in text
    assert "DROP TRIGGER" in text
    assert "DROP FUNCTION" in text


def test_migration_keeps_embedding_dimension_unbounded() -> None:
    text = MIGRATION.read_text(encoding="utf-8")

    assert 'sa.Column("vector", Vector(), nullable=False)' in text
    assert "Vector(1536)" not in text
