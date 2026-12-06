from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import (
    Chunk,
    Document,
    DocumentVersion,
    Embedding,
    IngestionJob,
    LicenseEvidence,
    Source,
)
from app.repositories.sqlalchemy import SqlAlchemyDocumentRepository

DATABASE_URL = os.environ.get("NUTRITION_TEST_DATABASE_URL")
pytestmark = pytest.mark.postgres


def test_postgres_has_extension_tables_and_hardening_objects() -> None:
    engine = create_engine(DATABASE_URL)
    with engine.connect() as connection:
        assert (
            connection.scalar(text("SELECT extname FROM pg_extension WHERE extname='vector'"))
            == "vector"
        )
        assert (
            connection.scalar(text("SELECT to_regclass('public.license_evidence')"))
            == "license_evidence"
        )
        assert (
            connection.scalar(text("SELECT to_regclass('public.document_versions')"))
            == "document_versions"
        )
        trigger_names = set(
            connection.scalars(text("SELECT tgname FROM pg_trigger WHERE NOT tgisinternal"))
        )
        assert "enforce_hardened_rights_gate_version" in trigger_names
        assert "prevent_document_version_provenance_mutation" in trigger_names


def make_approved_graph(session: Session) -> tuple[Source, DocumentVersion]:
    now = datetime.now(UTC)
    source = Source(
        name="CI source",
        authority="CI",
        jurisdiction="none",
        recommended=True,
        license_status="approved_for_kb",
        license_evidence_url="ci:source",
        license_reviewed_at=now,
        ingestion_eligible=True,
        eligibility_reason="CI",
    )
    document = Document(source=source, title="CI document", doc_type="fixture", language="en")
    version = DocumentVersion(
        document=document,
        version_label="ci-v1",
        content_hash="sha256:" + uuid4().hex,
        license_status="approved_for_kb",
        license_evidence_url="ci:version",
        license_reviewed_at=now,
        ingestion_eligible=True,
        approval_status="approved",
        is_active=True,
        eligibility_reason="CI",
    )
    session.add_all([source, document, version])
    session.flush()
    session.add(
        LicenseEvidence(
            document_version_id=version.document_version_id,
            evidence_uri="ci:version",
            evidence_type="fixture",
            permitted_operations=["store", "normalize", "embed", "retrieve", "cite"],
            reviewer_role="ci",
            reviewed_at=now,
            review_outcome="approved_for_kb",
        )
    )
    session.commit()
    return source, version


@pytest.mark.parametrize("review_outcome", ["restricted", "forbidden", "inconclusive"])
def test_negative_evidence_commits_and_revokes_version(review_outcome: str) -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        session.add(
            LicenseEvidence(
                document_version_id=version.document_version_id,
                evidence_uri=f"ci:{review_outcome}",
                evidence_type="revocation",
                permitted_operations=[],
                reviewer_role="ci",
                reviewed_at=datetime.now(UTC) + timedelta(seconds=1),
                review_outcome=review_outcome,
            )
        )
        session.commit()
        refreshed = session.get(DocumentVersion, version.document_version_id)
        assert refreshed is not None
        assert refreshed.ingestion_eligible is False
        assert refreshed.is_active is False
        assert not SqlAlchemyDocumentRepository(session).is_ingestion_allowed_for_version(
            version.document_version_id
        )


def test_reapproval_does_not_reactivate_revoked_version() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        session.add(
            LicenseEvidence(
                document_version_id=version.document_version_id,
                evidence_uri="ci:revoked",
                evidence_type="revocation",
                permitted_operations=[],
                reviewer_role="ci",
                reviewed_at=datetime.now(UTC) + timedelta(seconds=1),
                review_outcome="restricted",
            )
        )
        session.commit()
        session.add(
            LicenseEvidence(
                document_version_id=version.document_version_id,
                evidence_uri="ci:reapproved",
                evidence_type="terms",
                permitted_operations=["store", "normalize", "embed", "retrieve", "cite"],
                reviewer_role="ci",
                reviewed_at=datetime.now(UTC) + timedelta(seconds=2),
                review_outcome="approved_for_kb",
            )
        )
        session.commit()
        refreshed = session.get(DocumentVersion, version.document_version_id)
        assert refreshed is not None
        assert refreshed.ingestion_eligible is False
        assert refreshed.is_active is False


def test_latest_negative_decision_revokes_and_old_approval_cannot_restore() -> None:
    engine = create_engine(DATABASE_URL)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        source, version = make_approved_graph(session)
        repo = SqlAlchemyDocumentRepository(session)
        assert repo.is_ingestion_allowed_for_version(version.document_version_id)
        session.add(
            LicenseEvidence(
                document_version_id=version.document_version_id,
                evidence_uri="ci:revoked",
                evidence_type="revocation",
                permitted_operations=[],
                reviewer_role="ci",
                reviewed_at=datetime.now(UTC) + timedelta(seconds=1),
                review_outcome="restricted",
            )
        )
        session.commit()
        refreshed = session.get(DocumentVersion, version.document_version_id)
        assert refreshed is not None
        assert refreshed.ingestion_eligible is False
        assert refreshed.is_active is False
        assert not repo.is_ingestion_allowed_for_version(version.document_version_id)


@pytest.mark.parametrize(
    "operations",
    [
        None,
        "null",
        "{}",
        '"store"',
        "1",
        "true",
        "[]",
        '["store", 1, "normalize", "embed", "retrieve", "cite"]',
        '["store", "normalize", "embed", "retrieve"]',
        '["normalize", "embed", "retrieve", "cite"]',
        '["store", "embed", "retrieve", "cite"]',
        '["store", "normalize", "retrieve", "cite"]',
        '["store", "normalize", "embed", "cite"]',
        '["store", "normalize", "embed", "retrieve"]',
    ],
)
def test_invalid_permitted_operations_are_rejected_at_commit(operations: str | None) -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        operations_sql = "NULL" if operations is None else f"'{operations}'::jsonb"
        session.execute(
            text(
                "UPDATE license_evidence SET permitted_operations = "
                f"{operations_sql} WHERE document_version_id = :version_id"
            ),
            {"version_id": version.document_version_id},
        )
        session.commit()
        refreshed = session.get(DocumentVersion, version.document_version_id)
        assert refreshed is not None
        assert refreshed.ingestion_eligible is False
        assert refreshed.is_active is False


def test_missing_evidence_is_rejected_by_deferred_trigger_on_commit() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        source = Source(
            name="Missing evidence",
            authority="CI",
            jurisdiction="none",
            license_status="approved_for_kb",
            license_evidence_url="ci:source",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
            eligibility_reason="CI",
        )
        document = Document(source=source, title="Missing", doc_type="fixture", language="en")
        version = DocumentVersion(
            document=document,
            version_label="missing-v1",
            content_hash="sha256:" + uuid4().hex,
            license_status="approved_for_kb",
            license_evidence_url="ci:version",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
            approval_status="approved",
            is_active=True,
            eligibility_reason="CI",
        )
        session.add_all([source, document, version])
        with pytest.raises(IntegrityError):
            session.commit()


def test_equal_timestamps_use_decision_sequence_tie_break() -> None:
    engine = create_engine(DATABASE_URL)
    reviewed_at = datetime.now(UTC)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        session.add(
            LicenseEvidence(
                document_version_id=version.document_version_id,
                evidence_uri="ci:restricted-same-time",
                evidence_type="revocation",
                permitted_operations=[],
                reviewer_role="ci",
                reviewed_at=reviewed_at,
                review_outcome="restricted",
            )
        )
        session.commit()
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    "UPDATE document_versions SET ingestion_eligible = true "
                    "WHERE document_version_id = :version_id"
                ),
                {"version_id": version.document_version_id},
            )
            session.commit()


def test_license_evidence_history_is_append_only() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        evidence = session.scalar(
            text(
                "SELECT license_evidence_id FROM license_evidence "
                "WHERE document_version_id = :version_id"
            ),
            {"version_id": version.document_version_id},
        )
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    "UPDATE license_evidence SET review_outcome = 'forbidden' "
                    "WHERE license_evidence_id = :id"
                ),
                {"id": evidence},
            )
            session.commit()
        session.rollback()
        with pytest.raises(IntegrityError):
            session.execute(
                text("DELETE FROM license_evidence WHERE license_evidence_id = :id"),
                {"id": evidence},
            )
            session.commit()


def test_duplicate_decision_sequence_is_rejected() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    "INSERT INTO license_evidence "
                    "(license_evidence_id, decision_sequence, document_version_id, evidence_uri, "
                    "evidence_type, permitted_operations, reviewer_role, reviewed_at, "
                    "review_outcome) "
                    "VALUES (gen_random_uuid(), 1, :version_id, 'ci:duplicate', 'terms', "
                    '\'["store","normalize","embed","retrieve","cite"]\'::jsonb, '
                    "'ci', now(), 'approved_for_kb')"
                ),
                {"version_id": version.document_version_id},
            )
            session.commit()


def test_failed_evidence_write_rolls_back_without_revoking_existing_access() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    "INSERT INTO license_evidence "
                    "(license_evidence_id, decision_sequence, document_version_id, evidence_uri, "
                    "evidence_type, permitted_operations, reviewer_role, reviewed_at, "
                    "review_outcome) "
                    "VALUES (gen_random_uuid(), 1, :version_id, 'ci:duplicate', 'terms', "
                    "'[]'::jsonb, 'ci', now(), 'approved_for_kb')"
                ),
                {"version_id": version.document_version_id},
            )
            session.commit()
        session.rollback()
        refreshed = session.get(DocumentVersion, version.document_version_id)
        assert refreshed is not None
        assert refreshed.ingestion_eligible is True
        assert refreshed.is_active is True


def test_immutability_and_synthetic_gate_are_database_enforced() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        source, version = make_approved_graph(session)
        version.content_hash = "sha256:changed"
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
        source.synthetic_fixture = True
        source.source_kind = "synthetic_fixture"
        source.ingestion_eligible = True
        with pytest.raises(IntegrityError):
            session.commit()


def test_cross_source_ingestion_job_is_rejected() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        source, version = make_approved_graph(session)
        other = Source(
            name="Other",
            authority="CI",
            jurisdiction="none",
            recommended=False,
            license_status="unknown",
            ingestion_eligible=False,
            eligibility_reason="CI",
        )
        session.add(other)
        session.flush()
        session.add(
            IngestionJob(
                source_id=other.source_id,
                document_version_id=version.document_version_id,
                status="queued",
            )
        )
        with pytest.raises(IntegrityError):
            session.commit()


def test_chunk_provenance_and_embedding_dimensions_are_checked() -> None:
    engine = create_engine(DATABASE_URL)
    with Session(engine) as session:
        _, version = make_approved_graph(session)
        chunk = Chunk(
            document_version_id=version.document_version_id,
            ordinal=0,
            text="CI text",
            content_hash="sha256:" + uuid4().hex,
        )
        session.add(chunk)
        session.flush()
        session.add(Embedding(chunk_id=chunk.chunk_id, model_id="ci", dimensions=3, vector=[1, 2]))
        with pytest.raises(IntegrityError):
            session.commit()
