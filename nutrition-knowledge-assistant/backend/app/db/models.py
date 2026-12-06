from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy import (
    UUID as SAUUID,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(
            "NOT ingestion_eligible OR (license_status = 'approved_for_kb' "
            "AND license_evidence_url IS NOT NULL AND license_reviewed_at IS NOT NULL)",
            name="source_eligibility_requires_license_evidence",
        ),
        CheckConstraint(
            "license_status IN ("
            "'unknown', 'review_required', 'approved_for_kb', 'restricted', 'forbidden'"
            ")",
            name="source_license_status_allowed",
        ),
        CheckConstraint(
            "NOT synthetic_fixture OR (source_kind = 'synthetic_fixture' "
            "AND NOT ingestion_eligible)",
            name="source_synthetic_fixture_consistent",
        ),
        CheckConstraint(
            "source_kind <> 'synthetic_fixture' OR synthetic_fixture",
            name="source_kind_synthetic_fixture_consistent",
        ),
        Index("ix_sources_authority_jurisdiction", "authority", "jurisdiction"),
    )

    source_id: Mapped[UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(512), nullable=False)
    authority: Mapped[str] = mapped_column(String(128), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(128), nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(String(2048), unique=True)
    license_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    license_evidence_url: Mapped[str | None] = mapped_column(String(2048))
    license_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer_role: Mapped[str | None] = mapped_column(String(128))
    recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ingestion_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    eligibility_reason: Mapped[str] = mapped_column(Text, nullable=False)
    retrieval_priority: Mapped[str] = mapped_column(String(128), nullable=False, default="unranked")
    last_reviewed_at: Mapped[date | None] = mapped_column(Date)
    next_review_at: Mapped[date | None] = mapped_column(Date)
    source_kind: Mapped[str] = mapped_column(String(64), nullable=False, default="candidate")
    synthetic_fixture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    documents: Mapped[list[Document]] = relationship(back_populates="source", passive_deletes=True)
    ingestion_jobs: Mapped[list[IngestionJob]] = relationship(
        back_populates="source", passive_deletes=True
    )


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("source_id", "title", name="uq_documents_source_title"),
        Index("ix_documents_source_id", "source_id"),
    )

    document_id: Mapped[UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("sources.source_id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(1024), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(32), nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    source: Mapped[Source] = relationship(back_populates="documents")
    versions: Mapped[list[DocumentVersion]] = relationship(
        back_populates="document", cascade="save-update, merge", passive_deletes=True
    )


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        UniqueConstraint(
            "document_id", "content_hash", name="uq_document_versions_document_content_hash"
        ),
        UniqueConstraint(
            "document_id", "version_label", name="uq_document_versions_document_version_label"
        ),
        CheckConstraint(
            "NOT ingestion_eligible OR (license_status = 'approved_for_kb' "
            "AND license_evidence_url IS NOT NULL AND license_reviewed_at IS NOT NULL "
            "AND approval_status = 'approved' AND is_active = true AND synthetic_fixture = false)",
            name="document_versions_eligibility_requires_item_license",
        ),
        CheckConstraint(
            "license_status IN ("
            "'unknown', 'review_required', 'approved_for_kb', 'restricted', 'forbidden'"
            ")",
            name="document_versions_license_status_allowed",
        ),
        CheckConstraint(
            "approval_status IN ('approved', 'pending', 'rejected')",
            name="document_versions_approval_status_allowed",
        ),
        CheckConstraint(
            "NOT synthetic_fixture OR source_kind = 'synthetic_fixture'",
            name="document_versions_synthetic_source_kind_consistent",
        ),
        Index(
            "ix_document_versions_retrieval_eligible",
            "is_active",
            "approval_status",
            "ingestion_eligible",
        ),
        Index("ix_document_versions_document_id", "document_id"),
    )

    document_version_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    document_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True),
        ForeignKey("documents.document_id", ondelete="RESTRICT"),
        nullable=False,
    )
    version_label: Mapped[str] = mapped_column(String(256), nullable=False)
    published_at: Mapped[date | None] = mapped_column(Date)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version_url: Mapped[str | None] = mapped_column(String(2048))
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    license_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unknown")
    license_evidence_url: Mapped[str | None] = mapped_column(String(2048))
    license_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewer_role: Mapped[str | None] = mapped_column(String(128))
    ingestion_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    eligibility_reason: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    is_outdated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    synthetic_fixture: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_kind: Mapped[str] = mapped_column(String(64), nullable=False, default="candidate")
    population_tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    topic_tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    raw_uri: Mapped[str | None] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    document: Mapped[Document] = relationship(back_populates="versions")
    chunks: Mapped[list[Chunk]] = relationship(
        back_populates="document_version", passive_deletes=True
    )
    license_evidence: Mapped[list[LicenseEvidence]] = relationship(
        back_populates="document_version", passive_deletes=True
    )
    ingestion_jobs: Mapped[list[IngestionJob]] = relationship(
        back_populates="document_version", passive_deletes=True
    )


class LicenseEvidence(Base):
    __tablename__ = "license_evidence"
    __table_args__ = (
        CheckConstraint(
            "review_outcome IN ('approved_for_kb', 'restricted', 'forbidden', 'inconclusive')",
            name="license_evidence_review_outcome_allowed",
        ),
        Index(
            "ix_license_evidence_document_version_latest",
            "document_version_id",
            "decision_sequence",
        ),
        UniqueConstraint(
            "document_version_id",
            "decision_sequence",
            name="uq_license_evidence_document_version_decision_sequence",
        ),
    )

    license_evidence_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    decision_sequence: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), nullable=False
    )
    document_version_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True),
        ForeignKey("document_versions.document_version_id", ondelete="RESTRICT"),
        nullable=False,
    )
    evidence_uri: Mapped[str] = mapped_column(String(2048), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(64), nullable=False)
    rights_holder: Mapped[str | None] = mapped_column(String(512))
    permitted_operations: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    reviewer_role: Mapped[str] = mapped_column(String(128), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    review_outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    decision_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    document_version: Mapped[DocumentVersion] = relationship(back_populates="license_evidence")


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("document_version_id", "ordinal", name="uq_chunks_version_ordinal"),
        UniqueConstraint(
            "document_version_id", "content_hash", name="uq_chunks_version_content_hash"
        ),
        Index("ix_chunks_document_version_id", "document_version_id"),
    )

    chunk_id: Mapped[UUID] = mapped_column(SAUUID(as_uuid=True), primary_key=True, default=uuid4)
    document_version_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True),
        ForeignKey("document_versions.document_version_id", ondelete="RESTRICT"),
        nullable=False,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int | None] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    char_start: Mapped[int | None] = mapped_column(Integer)
    char_end: Mapped[int | None] = mapped_column(Integer)

    document_version: Mapped[DocumentVersion] = relationship(back_populates="chunks")
    embedding: Mapped[Embedding | None] = relationship(
        back_populates="chunk", passive_deletes=True, uselist=False
    )


class Embedding(Base):
    __tablename__ = "embeddings"
    __table_args__ = (
        CheckConstraint("dimensions > 0", name="embedding_dimensions_positive"),
        Index("ix_embeddings_model_id", "model_id"),
    )

    chunk_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("chunks.chunk_id", ondelete="RESTRICT"), primary_key=True
    )
    model_id: Mapped[str] = mapped_column(String(256), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    vector: Mapped[Any] = mapped_column(Vector(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    chunk: Mapped[Chunk] = relationship(back_populates="embedding")


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')",
            name="ingestion_jobs_status_allowed",
        ),
        Index("ix_ingestion_jobs_status_created", "status", "created_at"),
    )

    ingestion_job_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True), primary_key=True, default=uuid4
    )
    source_id: Mapped[UUID] = mapped_column(
        SAUUID(as_uuid=True), ForeignKey("sources.source_id", ondelete="RESTRICT"), nullable=False
    )
    document_version_id: Mapped[UUID | None] = mapped_column(
        SAUUID(as_uuid=True),
        ForeignKey("document_versions.document_version_id", ondelete="RESTRICT"),
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    stage: Mapped[str | None] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(128))
    error_message_safe: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    source: Mapped[Source] = relationship(back_populates="ingestion_jobs")
    document_version: Mapped[DocumentVersion | None] = relationship(back_populates="ingestion_jobs")
