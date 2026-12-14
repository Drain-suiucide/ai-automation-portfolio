"""harden rights decisions, provenance immutability, and cross-row integrity

Revision ID: 0002_persistence_rights_hardening
Revises: 0001_initial_schema
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_persistence_rights_hardening"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS source_kind varchar(64)
        """
    )
    op.execute(
        """
        UPDATE document_versions AS dv
        SET source_kind = s.source_kind
        FROM documents AS d JOIN sources AS s ON s.source_id = d.source_id
        WHERE d.document_id = dv.document_id AND dv.source_kind IS NULL
        """
    )
    op.execute("ALTER TABLE document_versions ALTER COLUMN source_kind SET DEFAULT 'candidate'")
    op.execute("ALTER TABLE document_versions ALTER COLUMN source_kind SET NOT NULL")
    op.create_check_constraint(
        "ck_sources_synthetic_fixture_consistent",
        "sources",
        "NOT synthetic_fixture OR (source_kind = 'synthetic_fixture' AND NOT ingestion_eligible)",
    )
    op.create_check_constraint(
        "ck_sources_source_kind_synthetic_consistent",
        "sources",
        "source_kind <> 'synthetic_fixture' OR synthetic_fixture",
    )
    op.create_check_constraint(
        "ck_document_versions_synthetic_source_kind_consistent",
        "document_versions",
        "NOT synthetic_fixture OR source_kind = 'synthetic_fixture'",
    )
    op.create_index(
        "ix_license_evidence_document_version_latest",
        "license_evidence",
        ["document_version_id", "reviewed_at", "license_evidence_id"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION license_operations_satisfy_json(p_operations json)
        RETURNS boolean
        LANGUAGE plpgsql
        IMMUTABLE
        AS $$
        DECLARE
          operation_value jsonb;
          operation_item jsonb;
        BEGIN
          IF p_operations IS NULL THEN
            RETURN false;
          END IF;
          operation_value := p_operations::jsonb;
          IF jsonb_typeof(operation_value) IS DISTINCT FROM 'array' THEN
            RETURN false;
          END IF;
          FOR operation_item IN SELECT value FROM jsonb_array_elements(operation_value)
          LOOP
            IF jsonb_typeof(operation_item) IS DISTINCT FROM 'string' THEN
              RETURN false;
            END IF;
          END LOOP;
          RETURN operation_value ?& ARRAY['store', 'normalize', 'embed', 'retrieve', 'cite'];
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION latest_license_evidence_is_eligible(p_version_id uuid)
        RETURNS boolean LANGUAGE sql STABLE AS $$
          WITH latest AS (
            SELECT le.* FROM license_evidence le
            WHERE le.document_version_id = p_version_id
            ORDER BY le.reviewed_at DESC, le.license_evidence_id DESC
            LIMIT 1
          )
          SELECT EXISTS (
            SELECT 1 FROM latest le
            WHERE le.review_outcome = 'approved_for_kb'
              AND license_operations_satisfy_json(le.permitted_operations)
          )
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_hardened_rights_gate()
        RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE version_id uuid; source_id_value uuid; latest license_evidence%ROWTYPE;
        BEGIN
          IF TG_TABLE_NAME = 'document_versions' THEN version_id := NEW.document_version_id;
          ELSIF TG_TABLE_NAME = 'license_evidence' THEN
            version_id := CASE WHEN TG_OP = 'DELETE' THEN OLD.document_version_id ELSE NEW.document_version_id END;
          ELSE RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
          END IF;
          SELECT d.source_id INTO source_id_value FROM document_versions dv JOIN documents d ON d.document_id=dv.document_id WHERE dv.document_version_id=version_id;
          SELECT le.* INTO latest FROM license_evidence le WHERE le.document_version_id=version_id ORDER BY le.reviewed_at DESC, le.license_evidence_id DESC LIMIT 1;
          IF EXISTS (SELECT 1 FROM document_versions dv JOIN documents d ON d.document_id=dv.document_id JOIN sources s ON s.source_id=d.source_id WHERE dv.document_version_id=version_id AND dv.ingestion_eligible AND (dv.synthetic_fixture OR dv.source_kind='synthetic_fixture' OR s.synthetic_fixture OR s.source_kind='synthetic_fixture' OR s.license_status IS DISTINCT FROM 'approved_for_kb' OR NOT s.ingestion_eligible OR dv.license_status IS DISTINCT FROM 'approved_for_kb' OR dv.license_evidence_url IS NULL OR latest IS NULL OR latest.review_outcome IS DISTINCT FROM 'approved_for_kb' OR latest.permitted_operations IS NULL OR NOT license_operations_satisfy_json(latest.permitted_operations))) THEN
            RAISE EXCEPTION 'latest rights decision or permitted operations do not authorize ingestion';
          END IF;
          RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
        END $$
        """
    )
    op.execute("DROP TRIGGER IF EXISTS enforce_document_version_license_gate ON document_versions")
    op.execute("DROP TRIGGER IF EXISTS enforce_license_evidence_license_gate ON license_evidence")
    op.execute(
        "CREATE CONSTRAINT TRIGGER enforce_hardened_rights_gate_version AFTER INSERT OR UPDATE ON document_versions DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION enforce_hardened_rights_gate()"
    )
    op.execute(
        "CREATE CONSTRAINT TRIGGER enforce_hardened_rights_gate_evidence AFTER INSERT OR UPDATE OR DELETE ON license_evidence DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION enforce_hardened_rights_gate()"
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_document_version_provenance_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.document_id IS DISTINCT FROM OLD.document_id OR NEW.version_label IS DISTINCT FROM OLD.version_label OR NEW.version_url IS DISTINCT FROM OLD.version_url OR NEW.content_hash IS DISTINCT FROM OLD.content_hash OR NEW.published_at IS DISTINCT FROM OLD.published_at OR NEW.retrieved_at IS DISTINCT FROM OLD.retrieved_at OR NEW.raw_uri IS DISTINCT FROM OLD.raw_uri THEN
            RAISE EXCEPTION 'document version provenance is immutable';
          END IF;
          RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER prevent_document_version_provenance_mutation BEFORE UPDATE ON document_versions FOR EACH ROW EXECUTE FUNCTION prevent_document_version_provenance_mutation()"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_chunk_content_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.document_version_id IS DISTINCT FROM OLD.document_version_id OR NEW.ordinal IS DISTINCT FROM OLD.ordinal OR NEW.text IS DISTINCT FROM OLD.text OR NEW.content_hash IS DISTINCT FROM OLD.content_hash THEN
            RAISE EXCEPTION 'chunk provenance is immutable';
          END IF;
          RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER prevent_chunk_content_mutation BEFORE UPDATE ON chunks FOR EACH ROW EXECUTE FUNCTION prevent_chunk_content_mutation()"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_embedding_dimension_matches_vector()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF vector_dims(NEW.vector) <> NEW.dimensions THEN
            RAISE EXCEPTION 'embedding dimensions must match pgvector dimensions';
          END IF;
          RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER enforce_embedding_dimension_matches_vector BEFORE INSERT OR UPDATE ON embeddings FOR EACH ROW EXECUTE FUNCTION enforce_embedding_dimension_matches_vector()"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_job_source_matches_version()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.document_version_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM document_versions dv JOIN documents d ON d.document_id=dv.document_id WHERE dv.document_version_id=NEW.document_version_id AND d.source_id=NEW.source_id) THEN
            RAISE EXCEPTION 'ingestion job source must match document version source';
          END IF;
          RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER enforce_job_source_matches_version BEFORE INSERT OR UPDATE ON ingestion_jobs FOR EACH ROW EXECUTE FUNCTION enforce_job_source_matches_version()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS enforce_embedding_dimension_matches_vector ON embeddings")
    op.execute("DROP FUNCTION IF EXISTS enforce_embedding_dimension_matches_vector()")
    op.execute("DROP TRIGGER IF EXISTS enforce_job_source_matches_version ON ingestion_jobs")
    op.execute("DROP FUNCTION IF EXISTS enforce_job_source_matches_version()")
    op.execute("DROP TRIGGER IF EXISTS prevent_chunk_content_mutation ON chunks")
    op.execute("DROP FUNCTION IF EXISTS prevent_chunk_content_mutation()")
    op.execute(
        "DROP TRIGGER IF EXISTS prevent_document_version_provenance_mutation ON document_versions"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_document_version_provenance_mutation()")
    op.execute("DROP TRIGGER IF EXISTS enforce_hardened_rights_gate_version ON document_versions")
    op.execute("DROP TRIGGER IF EXISTS enforce_hardened_rights_gate_evidence ON license_evidence")
    op.execute("DROP FUNCTION IF EXISTS enforce_hardened_rights_gate()")
    op.execute("DROP FUNCTION IF EXISTS latest_license_evidence_is_eligible(uuid)")
    op.execute("DROP FUNCTION IF EXISTS license_operations_satisfy_json(json)")
    op.drop_index("ix_license_evidence_document_version_latest", table_name="license_evidence")
    op.drop_constraint(
        "ck_document_versions_synthetic_source_kind_consistent", "document_versions", type_="check"
    )
    op.drop_constraint("ck_sources_source_kind_synthetic_consistent", "sources", type_="check")
    op.drop_constraint("ck_sources_synthetic_fixture_consistent", "sources", type_="check")
    op.execute("ALTER TABLE document_versions DROP COLUMN IF EXISTS source_kind")
