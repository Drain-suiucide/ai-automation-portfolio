from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, DocumentVersion, LicenseEvidence, Source
from app.repositories.contracts import REQUIRED_LICENSE_OPERATIONS, IngestionEligibilityError


class SqlAlchemyDocumentRepository:
    """Persistence boundary for rights-aware document/version access."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def is_ingestion_allowed(
        self,
        *,
        source_id: UUID,
        license_status: str,
        license_evidence_url: str | None,
        license_reviewed_at: datetime | None,
        synthetic_fixture: bool,
    ) -> bool:
        source = self.session.get(Source, source_id)
        if source is None:
            raise IngestionEligibilityError("source_not_found")
        if (
            source.license_status != "approved_for_kb"
            or not source.ingestion_eligible
            or source.license_evidence_url is None
            or source.license_reviewed_at is None
        ):
            raise IngestionEligibilityError("source_license_not_approved")
        if (
            license_status != "approved_for_kb"
            or license_evidence_url is None
            or license_reviewed_at is None
            or synthetic_fixture
        ):
            raise IngestionEligibilityError("version_license_not_approved")
        return True

    def is_ingestion_allowed_for_version(self, document_version_id: UUID) -> bool:
        version = self.session.get(DocumentVersion, document_version_id)
        if version is None:
            raise IngestionEligibilityError("document_version_not_found")
        source = version.document.source if version.document is not None else None
        latest_evidence = self.session.scalars(
            select(LicenseEvidence)
            .where(LicenseEvidence.document_version_id == document_version_id)
            .order_by(
                LicenseEvidence.reviewed_at.desc(),
                LicenseEvidence.license_evidence_id.desc(),
            )
            .limit(1)
        ).first()
        permitted_operations = (
            set(latest_evidence.permitted_operations or []) if latest_evidence else set()
        )
        return bool(
            source
            and not source.synthetic_fixture
            and source.source_kind != "synthetic_fixture"
            and source.license_status == "approved_for_kb"
            and source.ingestion_eligible
            and source.license_evidence_url
            and source.license_reviewed_at
            and version.license_status == "approved_for_kb"
            and version.license_evidence_url
            and version.license_reviewed_at
            and latest_evidence is not None
            and version.license_evidence_url == latest_evidence.evidence_uri
            and version.ingestion_eligible
            and version.approval_status == "approved"
            and version.is_active
            and not version.synthetic_fixture
            and latest_evidence is not None
            and latest_evidence.review_outcome == "approved_for_kb"
            and REQUIRED_LICENSE_OPERATIONS <= permitted_operations
        )

    def list_retrieval_versions(self) -> list[DocumentVersion]:
        latest_evidence = (
            select(LicenseEvidence.license_evidence_id)
            .where(LicenseEvidence.document_version_id == DocumentVersion.document_version_id)
            .order_by(
                LicenseEvidence.reviewed_at.desc(),
                LicenseEvidence.license_evidence_id.desc(),
            )
            .limit(1)
            .correlate_except(LicenseEvidence)
            .scalar_subquery()
        )
        statement = (
            select(DocumentVersion)
            .join(DocumentVersion.document)
            .join(DocumentVersion.document.property.mapper.class_.source)
            .join(
                LicenseEvidence,
                LicenseEvidence.license_evidence_id == latest_evidence,
            )
            .where(
                DocumentVersion.is_active.is_(True),
                DocumentVersion.approval_status == "approved",
                DocumentVersion.ingestion_eligible.is_(True),
                DocumentVersion.synthetic_fixture.is_(False),
                DocumentVersion.source_kind != "synthetic_fixture",
                DocumentVersion.license_status == "approved_for_kb",
                LicenseEvidence.review_outcome == "approved_for_kb",
                Source.ingestion_eligible.is_(True),
                Source.license_status == "approved_for_kb",
                Source.synthetic_fixture.is_(False),
                Source.source_kind != "synthetic_fixture",
            )
            .distinct()
        )
        return list(self.session.scalars(statement))

    def get_chunk(self, chunk_id: UUID) -> Chunk | None:
        return self.session.get(Chunk, chunk_id)
