"""initial provenance and rights-aware persistence schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "sources",
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=512), nullable=False),
        sa.Column("authority", sa.String(length=128), nullable=False),
        sa.Column("jurisdiction", sa.String(length=128), nullable=False),
        sa.Column("canonical_url", sa.String(length=2048), nullable=True),
        sa.Column("license_status", sa.String(length=32), nullable=False),
        sa.Column("license_evidence_url", sa.String(length=2048), nullable=True),
        sa.Column("license_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_role", sa.String(length=128), nullable=True),
        sa.Column("recommended", sa.Boolean(), nullable=False),
        sa.Column("ingestion_eligible", sa.Boolean(), nullable=False),
        sa.Column("eligibility_reason", sa.Text(), nullable=False),
        sa.Column("retrieval_priority", sa.String(length=128), nullable=False),
        sa.Column("last_reviewed_at", sa.Date(), nullable=True),
        sa.Column("next_review_at", sa.Date(), nullable=True),
        sa.Column("source_kind", sa.String(length=64), nullable=False),
        sa.Column("synthetic_fixture", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "NOT ingestion_eligible OR (license_status = 'approved_for_kb' "
            "AND license_evidence_url IS NOT NULL AND license_reviewed_at IS NOT NULL)",
            name="ck_sources_source_eligibility_requires_license_evidence",
        ),
        sa.CheckConstraint(
            "license_status IN ("
            "'unknown', 'review_required', 'approved_for_kb', 'restricted', 'forbidden'"
            ")",
            name="ck_sources_source_license_status_allowed",
        ),
        sa.PrimaryKeyConstraint("source_id", name="pk_sources"),
        sa.UniqueConstraint("canonical_url", name="uq_sources_canonical_url"),
    )
    op.create_index("ix_sources_authority_jurisdiction", "sources", ["authority", "jurisdiction"])

    op.create_table(
        "documents",
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=1024), nullable=False),
        sa.Column("doc_type", sa.String(length=32), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.source_id"],
            name="fk_documents_source_id_sources",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("document_id", name="pk_documents"),
        sa.UniqueConstraint("source_id", "title", name="uq_documents_source_title"),
    )
    op.create_index("ix_documents_source_id", "documents", ["source_id"])

    op.create_table(
        "document_versions",
        sa.Column("document_version_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("version_label", sa.String(length=256), nullable=False),
        sa.Column("published_at", sa.Date(), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version_url", sa.String(length=2048), nullable=True),
        sa.Column("content_hash", sa.String(length=128), nullable=False),
        sa.Column("license_status", sa.String(length=32), nullable=False),
        sa.Column("license_evidence_url", sa.String(length=2048), nullable=True),
        sa.Column("license_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_role", sa.String(length=128), nullable=True),
        sa.Column("ingestion_eligible", sa.Boolean(), nullable=False),
        sa.Column("eligibility_reason", sa.Text(), nullable=False),
        sa.Column("approval_status", sa.String(length=16), nullable=False),
        sa.Column("is_outdated", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("synthetic_fixture", sa.Boolean(), nullable=False),
        sa.Column("population_tags", sa.JSON(), nullable=False),
        sa.Column("topic_tags", sa.JSON(), nullable=False),
        sa.Column("raw_uri", sa.String(length=2048), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "NOT ingestion_eligible OR (license_status = 'approved_for_kb' "
            "AND license_evidence_url IS NOT NULL AND license_reviewed_at IS NOT NULL "
            "AND approval_status = 'approved' AND is_active = true AND synthetic_fixture = false)",
            name="ck_document_versions_eligibility_requires_item_license",
        ),
        sa.CheckConstraint(
            "license_status IN ("
            "'unknown', 'review_required', 'approved_for_kb', 'restricted', 'forbidden'"
            ")",
            name="ck_document_versions_license_status_allowed",
        ),
        sa.CheckConstraint(
            "approval_status IN ('approved', 'pending', 'rejected')",
            name="ck_document_versions_approval_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.document_id"],
            name="fk_document_versions_document_id_documents",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("document_version_id", name="pk_document_versions"),
        sa.UniqueConstraint(
            "document_id", "content_hash", name="uq_document_versions_document_content_hash"
        ),
        sa.UniqueConstraint(
            "document_id", "version_label", name="uq_document_versions_document_version_label"
        ),
    )
    op.create_index("ix_document_versions_document_id", "document_versions", ["document_id"])
    op.create_index(
        "ix_document_versions_retrieval_eligible",
        "document_versions",
        ["is_active", "approval_status", "ingestion_eligible"],
    )

    op.create_table(
        "license_evidence",
        sa.Column("license_evidence_id", sa.UUID(), nullable=False),
        sa.Column("document_version_id", sa.UUID(), nullable=False),
        sa.Column("evidence_uri", sa.String(length=2048), nullable=False),
        sa.Column("evidence_type", sa.String(length=64), nullable=False),
        sa.Column("rights_holder", sa.String(length=512), nullable=True),
        sa.Column("permitted_operations", sa.JSON(), nullable=False),
        sa.Column("reviewer_role", sa.String(length=128), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_outcome", sa.String(length=32), nullable=False),
        sa.Column("decision_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "review_outcome IN ('approved_for_kb', 'restricted', 'forbidden', 'inconclusive')",
            name="ck_license_evidence_review_outcome_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id"],
            ["document_versions.document_version_id"],
            name="fk_license_evidence_document_version_id_document_versions",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("license_evidence_id", name="pk_license_evidence"),
    )
    op.create_index(
        "ix_license_evidence_document_version_reviewed",
        "license_evidence",
        ["document_version_id", "reviewed_at"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_document_version_license_gate()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
            target_version_id uuid;
            target_source_id uuid;
        BEGIN
            IF TG_TABLE_NAME = 'document_versions' THEN
                target_version_id := NEW.document_version_id;
            ELSIF TG_TABLE_NAME = 'license_evidence' THEN
                IF TG_OP = 'DELETE' THEN
                    target_version_id := OLD.document_version_id;
                ELSE
                    target_version_id := NEW.document_version_id;
                END IF;
            ELSE
                SELECT dv.document_version_id
                INTO target_version_id
                FROM document_versions AS dv
                JOIN documents AS d ON d.document_id = dv.document_id
                WHERE d.source_id = NEW.source_id
                  AND dv.ingestion_eligible
                LIMIT 1;
            END IF;

            IF target_version_id IS NULL THEN
                IF TG_OP = 'DELETE' THEN
                    RETURN OLD;
                END IF;
                RETURN NEW;
            END IF;

            SELECT d.source_id
            INTO target_source_id
            FROM document_versions AS dv
            JOIN documents AS d ON d.document_id = dv.document_id
            WHERE dv.document_version_id = target_version_id;

            IF EXISTS (
                SELECT 1
                FROM document_versions AS dv
                WHERE dv.document_version_id = target_version_id
                  AND dv.ingestion_eligible
                  AND (
                      dv.license_status <> 'approved_for_kb'
                      OR dv.license_evidence_url IS NULL
                      OR dv.license_reviewed_at IS NULL
                      OR dv.approval_status <> 'approved'
                      OR NOT dv.is_active
                      OR dv.synthetic_fixture
                      OR NOT EXISTS (
                          SELECT 1
                          FROM license_evidence AS le
                          WHERE le.document_version_id = dv.document_version_id
                            AND le.review_outcome = 'approved_for_kb'
                            AND le.reviewed_at IS NOT NULL
                      )
                      OR NOT EXISTS (
                          SELECT 1
                          FROM sources AS s
                          WHERE s.source_id = target_source_id
                            AND s.license_status = 'approved_for_kb'
                            AND s.license_evidence_url IS NOT NULL
                            AND s.license_reviewed_at IS NOT NULL
                            AND s.ingestion_eligible
                            AND NOT s.synthetic_fixture
                      )
                  )
            ) THEN
                RAISE EXCEPTION
                    'ingestion eligibility requires approved source and version license evidence';
            END IF;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_license_evidence_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        BEGIN
            RAISE EXCEPTION 'license evidence is append-only';
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER enforce_document_version_license_gate
        AFTER INSERT OR UPDATE ON document_versions
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION enforce_document_version_license_gate()
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER enforce_license_evidence_license_gate
        AFTER INSERT OR UPDATE OR DELETE ON license_evidence
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION enforce_document_version_license_gate()
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER enforce_source_license_gate
        AFTER INSERT OR UPDATE ON sources
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION enforce_document_version_license_gate()
        """
    )
    op.execute(
        """
        CREATE TRIGGER prevent_license_evidence_mutation
        BEFORE UPDATE OR DELETE ON license_evidence
        FOR EACH ROW EXECUTE FUNCTION prevent_license_evidence_mutation()
        """
    )

    op.create_table(
        "chunks",
        sa.Column("chunk_id", sa.UUID(), nullable=False),
        sa.Column("document_version_id", sa.UUID(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("content_hash", sa.String(length=128), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=True),
        sa.Column("char_end", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["document_version_id"],
            ["document_versions.document_version_id"],
            name="fk_chunks_document_version_id_document_versions",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("chunk_id", name="pk_chunks"),
        sa.UniqueConstraint("document_version_id", "ordinal", name="uq_chunks_version_ordinal"),
        sa.UniqueConstraint(
            "document_version_id", "content_hash", name="uq_chunks_version_content_hash"
        ),
    )
    op.create_index("ix_chunks_document_version_id", "chunks", ["document_version_id"])

    op.create_table(
        "embeddings",
        sa.Column("chunk_id", sa.UUID(), nullable=False),
        sa.Column("model_id", sa.String(length=256), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("vector", Vector(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("dimensions > 0", name="ck_embeddings_embedding_dimensions_positive"),
        sa.ForeignKeyConstraint(
            ["chunk_id"],
            ["chunks.chunk_id"],
            name="fk_embeddings_chunk_id_chunks",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("chunk_id", name="pk_embeddings"),
    )
    op.create_index("ix_embeddings_model_id", "embeddings", ["model_id"])

    op.create_table(
        "ingestion_jobs",
        sa.Column("ingestion_job_id", sa.UUID(), nullable=False),
        sa.Column("source_id", sa.UUID(), nullable=False),
        sa.Column("document_version_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=True),
        sa.Column("error_code", sa.String(length=128), nullable=True),
        sa.Column("error_message_safe", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')",
            name="ck_ingestion_jobs_ingestion_jobs_status_allowed",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id"],
            ["document_versions.document_version_id"],
            name="fk_ingestion_jobs_document_version_id_document_versions",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.source_id"],
            name="fk_ingestion_jobs_source_id_sources",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("ingestion_job_id", name="pk_ingestion_jobs"),
    )
    op.create_index("ix_ingestion_jobs_status_created", "ingestion_jobs", ["status", "created_at"])


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS prevent_license_evidence_mutation ON license_evidence")
    op.execute("DROP TRIGGER IF EXISTS enforce_source_license_gate ON sources")
    op.execute("DROP TRIGGER IF EXISTS enforce_license_evidence_license_gate ON license_evidence")
    op.execute("DROP TRIGGER IF EXISTS enforce_document_version_license_gate ON document_versions")
    op.execute("DROP FUNCTION IF EXISTS prevent_license_evidence_mutation()")
    op.execute("DROP FUNCTION IF EXISTS enforce_document_version_license_gate()")
    op.drop_index("ix_ingestion_jobs_status_created", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")
    op.drop_index("ix_embeddings_model_id", table_name="embeddings")
    op.drop_table("embeddings")
    op.drop_index("ix_chunks_document_version_id", table_name="chunks")
    op.drop_table("chunks")
    op.drop_index("ix_license_evidence_document_version_reviewed", table_name="license_evidence")
    op.drop_table("license_evidence")
    op.drop_index("ix_document_versions_retrieval_eligible", table_name="document_versions")
    op.drop_index("ix_document_versions_document_id", table_name="document_versions")
    op.drop_table("document_versions")
    op.drop_index("ix_documents_source_id", table_name="documents")
    op.drop_table("documents")
    op.drop_index("ix_sources_authority_jurisdiction", table_name="sources")
    op.drop_table("sources")
    op.execute("DROP EXTENSION IF EXISTS vector")
