from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.db.models import Chunk, DocumentVersion

REQUIRED_LICENSE_OPERATIONS = frozenset({"store", "normalize", "embed", "retrieve", "cite"})


class IngestionEligibilityError(ValueError):
    """Raised when rights or provenance do not permit ingestion."""


class DocumentRepository(Protocol):
    def is_ingestion_allowed(
        self,
        *,
        source_id: UUID,
        license_status: str,
        license_evidence_url: str | None,
        license_reviewed_at: datetime | None,
        synthetic_fixture: bool,
    ) -> bool: ...

    def is_ingestion_allowed_for_version(self, document_version_id: UUID) -> bool: ...

    def list_retrieval_versions(self) -> list[DocumentVersion]: ...

    def get_chunk(self, chunk_id: UUID) -> Chunk | None: ...
