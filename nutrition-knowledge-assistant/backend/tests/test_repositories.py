from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import Document, DocumentVersion, LicenseEvidence, Source
from app.repositories.sqlalchemy import IngestionEligibilityError, SqlAlchemyDocumentRepository


def source(**values: object) -> Source:
    defaults: dict[str, object] = {
        "source_id": uuid4(),
        "name": "Source",
        "authority": "SYNTHETIC_DEMO",
        "jurisdiction": "none",
        "recommended": False,
        "license_status": "unknown",
        "ingestion_eligible": False,
        "eligibility_reason": "test",
    }
    defaults.update(values)
    return Source(**defaults)


def test_unknown_source_license_is_rejected() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        repo = SqlAlchemyDocumentRepository(session)
        candidate = source()
        session.add(candidate)
        session.flush()
        with pytest.raises(IngestionEligibilityError):
            repo.is_ingestion_allowed(
                source_id=candidate.source_id,
                license_status="approved_for_kb",
                license_evidence_url="https://example.invalid/item-rights",
                license_reviewed_at=datetime.now(UTC),
                synthetic_fixture=False,
            )


def test_source_approval_does_not_authorize_version_without_evidence_row() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        candidate = source(
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/source-rights",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
        )
        document = Document(
            document_id=uuid4(),
            source=candidate,
            title="Document",
            doc_type="fixture",
            language="en",
        )
        version = DocumentVersion(
            document_version_id=uuid4(),
            document=document,
            version_label="v1",
            content_hash="sha256:" + "a" * 64,
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/version-rights",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
            approval_status="approved",
            is_active=True,
            eligibility_reason="test",
        )
        session.add_all([candidate, document, version])
        session.flush()
        repo = SqlAlchemyDocumentRepository(session)
        assert repo.is_ingestion_allowed_for_version(version.document_version_id) is False


def test_approved_version_requires_approved_evidence_and_is_listed() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        candidate = source(
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/source-rights",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
        )
        document = Document(
            document_id=uuid4(),
            source=candidate,
            title="Document",
            doc_type="fixture",
            language="en",
        )
        version = DocumentVersion(
            document_version_id=uuid4(),
            document=document,
            version_label="v1",
            content_hash="sha256:" + "b" * 64,
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/version-rights",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
            approval_status="approved",
            is_active=True,
            eligibility_reason="test",
        )
        session.add_all([candidate, document, version])
        session.flush()
        session.add(
            LicenseEvidence(
                license_evidence_id=uuid4(),
                decision_sequence=1,
                document_version_id=version.document_version_id,
                evidence_uri="https://example.invalid/version-rights",
                evidence_type="terms",
                permitted_operations=["store", "normalize", "embed", "retrieve", "cite"],
                reviewer_role="test",
                reviewed_at=datetime.now(UTC),
                review_outcome="approved_for_kb",
            )
        )
        session.commit()
        repo = SqlAlchemyDocumentRepository(session)
        assert repo.is_ingestion_allowed_for_version(version.document_version_id) is True
        assert [item.document_version_id for item in repo.list_retrieval_versions()] == [
            version.document_version_id
        ]


def test_latest_restricted_evidence_revokes_prior_approval() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    reviewed_at = datetime.now(UTC)
    with Session(engine) as session:
        candidate = source(
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/source-rights",
            license_reviewed_at=reviewed_at,
            ingestion_eligible=True,
        )
        document = Document(
            document_id=uuid4(),
            source=candidate,
            title="Document",
            doc_type="fixture",
            language="en",
        )
        version = DocumentVersion(
            document_version_id=uuid4(),
            document=document,
            version_label="v1",
            content_hash="sha256:" + "d" * 64,
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/version-rights",
            license_reviewed_at=reviewed_at,
            ingestion_eligible=True,
            approval_status="approved",
            is_active=True,
            eligibility_reason="test",
        )
        session.add_all([candidate, document, version])
        session.flush()
        session.add_all(
            [
                LicenseEvidence(
                    license_evidence_id=uuid4(),
                    decision_sequence=1,
                    document_version_id=version.document_version_id,
                    evidence_uri="https://example.invalid/approved",
                    evidence_type="terms",
                    permitted_operations=["store", "normalize", "embed", "retrieve", "cite"],
                    reviewer_role="test",
                    reviewed_at=reviewed_at,
                    review_outcome="approved_for_kb",
                ),
                LicenseEvidence(
                    license_evidence_id=uuid4(),
                    decision_sequence=2,
                    document_version_id=version.document_version_id,
                    evidence_uri="https://example.invalid/revoked",
                    evidence_type="revocation",
                    permitted_operations=[],
                    reviewer_role="test",
                    reviewed_at=reviewed_at,
                    review_outcome="restricted",
                ),
            ]
        )
        session.commit()
        assert (
            SqlAlchemyDocumentRepository(session).is_ingestion_allowed_for_version(
                version.document_version_id
            )
            is False
        )


def test_missing_required_permitted_operation_blocks_access() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        candidate = source(
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/source-rights",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
        )
        document = Document(
            document_id=uuid4(),
            source=candidate,
            title="Document",
            doc_type="fixture",
            language="en",
        )
        version = DocumentVersion(
            document_version_id=uuid4(),
            document=document,
            version_label="v1",
            content_hash="sha256:" + "e" * 64,
            license_status="approved_for_kb",
            license_evidence_url="https://example.invalid/version-rights",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=True,
            approval_status="approved",
            is_active=True,
            eligibility_reason="test",
        )
        session.add_all([candidate, document, version])
        session.flush()
        session.add(
            LicenseEvidence(
                decision_sequence=1,
                document_version_id=version.document_version_id,
                evidence_uri="https://example.invalid/incomplete",
                evidence_type="terms",
                permitted_operations=["store", "normalize", "embed", "retrieve"],
                reviewer_role="test",
                reviewed_at=datetime.now(UTC),
                review_outcome="approved_for_kb",
            )
        )
        session.commit()
        assert (
            SqlAlchemyDocumentRepository(session).is_ingestion_allowed_for_version(
                version.document_version_id
            )
            is False
        )


def test_synthetic_source_is_not_eligible_even_with_approved_metadata() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        candidate = source(
            source_kind="synthetic_fixture",
            synthetic_fixture=True,
            license_status="approved_for_kb",
            license_evidence_url="internal:synthetic",
            license_reviewed_at=datetime.now(UTC),
            ingestion_eligible=False,
        )
        session.add(candidate)
        session.commit()
        with pytest.raises(IngestionEligibilityError):
            SqlAlchemyDocumentRepository(session).is_ingestion_allowed(
                source_id=candidate.source_id,
                license_status="approved_for_kb",
                license_evidence_url="internal:synthetic",
                license_reviewed_at=datetime.now(UTC),
                synthetic_fixture=True,
            )


def test_inactive_version_is_stored_but_excluded() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        candidate = source()
        document = Document(
            document_id=uuid4(),
            source=candidate,
            title="Document",
            doc_type="fixture",
            language="en",
        )
        version = DocumentVersion(
            document_version_id=uuid4(),
            document=document,
            version_label="v1",
            content_hash="sha256:" + "c" * 64,
            eligibility_reason="retired",
            is_active=False,
        )
        session.add_all([candidate, document, version])
        session.commit()
        repo = SqlAlchemyDocumentRepository(session)
        assert session.get(DocumentVersion, version.document_version_id) is not None
        assert repo.list_retrieval_versions() == []
