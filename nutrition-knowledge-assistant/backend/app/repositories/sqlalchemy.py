from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, DocumentVersion, LicenseEvidence, Source
from app.repositories.contracts import IngestionEligibilityError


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
        evidence = self.session.scalar(
            select(LicenseEvidence.license_evidence_id).where(
                LicenseEvidence.document_version_id == document_version_id,
                LicenseEvidence.review_outcome == "approved_for_kb",
            )
        )
        return bool(
            source
            and source.license_status == "approved_for_kb"
            and source.ingestion_eligible
            and source.license_evidence_url
            and source.license_reviewed_at
            and version.license_status == "approved_for_kb"
            and version.license_evidence_url
            and version.license_reviewed_at
            and version.ingestion_eligible
            and version.approval_status == "approved"
            and version.is_active
            and not version.synthetic_fixture
            and evidence
        )

    def list_retrieval_versions(self) -> list[DocumentVersion]:
        statement = (
            select(DocumentVersion)
            .join(DocumentVersion.document)
            .join(DocumentVersion.document.property.mapper.class_.source)
            .join(
                LicenseEvidence,
                LicenseEvidence.document_version_id == DocumentVersion.document_version_id,
            )
            .where(
                DocumentVersion.is_active.is_(True),
                DocumentVersion.approval_status == "approved",
                DocumentVersion.ingestion_eligible.is_(True),
                DocumentVersion.synthetic_fixture.is_(False),
                DocumentVersion.license_status == "approved_for_kb",
                LicenseEvidence.review_outcome == "approved_for_kb",
                Source.ingestion_eligible.is_(True),
                Source.license_status == "approved_for_kb",
            )
            .distinct()
        )
        return list(self.session.scalars(statement))

    def get_chunk(self, chunk_id: UUID) -> Chunk | None:
        return self.session.get(Chunk, chunk_id)
