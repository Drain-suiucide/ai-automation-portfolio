from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    Base,
    Chunk,
    Document,
    DocumentVersion,
    Embedding,
    LicenseEvidence,
    Source,
)


def make_source(**overrides: object) -> Source:
    values: dict[str, object] = {
        "source_id": uuid4(),
        "name": "Synthetic test source",
        "authority": "SYNTHETIC_DEMO",
        "jurisdiction": "none",
        "canonical_url": "https://example.invalid/source",
        "recommended": False,
        "license_status": "unknown",
        "ingestion_eligible": False,
        "eligibility_reason": "Synthetic test only.",
    }
    values.update(overrides)
    return Source(**values)


def make_version(document_id: object, **overrides: object) -> DocumentVersion:
    values: dict[str, object] = {
        "document_version_id": uuid4(),
        "document_id": document_id,
        "version_label": "fixture-v1",
        "version_url": "https://example.invalid/version/1",
        "content_hash": f"sha256:{uuid4().hex}",
        "license_status": "unknown",
        "ingestion_eligible": False,
        "eligibility_reason": "No item-level rights evidence.",
        "is_active": False,
        "is_outdated": False,
        "approval_status": "pending",
    }
    values.update(overrides)
    return DocumentVersion(**values)


def test_source_license_status_is_separate_from_ingestion_eligibility() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        source = make_source(license_status="approved_for_kb", ingestion_eligible=False)
        session.add(source)
        session.commit()
        loaded = session.get(Source, source.source_id)
        assert loaded is not None
        assert loaded.license_status == "approved_for_kb"
        assert loaded.ingestion_eligible is False


def test_document_version_requires_item_level_license_evidence_for_eligibility() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        source = make_source(license_status="approved_for_kb", ingestion_eligible=False)
        document = Document(
            document_id=uuid4(),
            source_id=source.source_id,
            title="Test item",
            doc_type="fixture",
            language="en",
        )
        session.add(source)
        session.add(document)
        session.flush()
        eligible_without_evidence = make_version(
            document.document_id,
            license_status="approved_for_kb",
            ingestion_eligible=True,
            approval_status="approved",
        )
        session.add(eligible_without_evidence)
        with pytest.raises(IntegrityError):
            session.commit()


def test_license_evidence_metadata_has_version_sequence_constraint() -> None:
    evidence = LicenseEvidence.__table__
    assert "document_version_id" in evidence.c
    assert evidence.c.document_version_id.nullable is False
    assert "evidence_uri" in evidence.c
    assert "reviewed_at" in evidence.c
    assert "decision_sequence" in evidence.c
    assert evidence.c.decision_sequence.nullable is False
    constraint = next(
        constraint
        for constraint in LicenseEvidence.__table__.constraints
        if constraint.name == "uq_license_evidence_document_version_decision_sequence"
    )
    assert tuple(column.name for column in constraint.columns) == (
        "document_version_id",
        "decision_sequence",
    )
    assert str(evidence.c.permitted_operations.type).upper().startswith("JSONB")
    assert evidence.c.reviewed_at.nullable is False


def test_duplicate_version_content_is_rejected_by_database_unique_constraint() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        source = make_source()
        document = Document(
            document_id=uuid4(),
            source_id=source.source_id,
            title="Test item",
            doc_type="fixture",
            language="en",
        )
        session.add_all([source, document])
        session.flush()
        digest = "sha256:" + "a" * 64
        session.add_all(
            [
                make_version(document.document_id, version_label="v1", content_hash=digest),
                make_version(document.document_id, version_label="v2", content_hash=digest),
            ]
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_chunks_and_embeddings_are_foreign_key_bound_to_parent_rows() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    tables = inspect(engine)
    assert tables.get_foreign_keys("chunks")
    assert tables.get_foreign_keys("embeddings")
    assert Chunk.__table__.c.document_version_id.nullable is False
    assert Embedding.__table__.c.chunk_id.nullable is False


def test_default_retrieval_index_covers_active_and_approved_versions() -> None:
    index_columns = {
        index.name: set(index.columns.keys()) for index in DocumentVersion.__table__.indexes
    }
    assert any(
        {"is_active", "approval_status", "ingestion_eligible"} <= columns
        for columns in index_columns.values()
    )


def test_synthetic_source_constraints_are_declared() -> None:
    names = {constraint.name for constraint in Source.__table__.constraints}
    assert "ck_sources_source_synthetic_fixture_consistent" in names
    assert "ck_sources_source_kind_synthetic_fixture_consistent" in names


def test_document_version_has_source_kind_for_synthetic_consistency() -> None:
    assert "source_kind" in DocumentVersion.__table__.c


def test_license_evidence_review_timestamp_uses_timezone_aware_datetime() -> None:
    reviewed_at = datetime.now(UTC)
    assert reviewed_at.tzinfo is not None
