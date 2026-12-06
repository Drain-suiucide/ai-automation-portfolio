"""make license evidence operations typed and sequence-ordered

Revision ID: 0003_license_evidence_jsonb_sequence
Revises: 0002_persistence_rights_hardening
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "0003_license_evidence_jsonb_sequence"
down_revision: str | None = "0002_persistence_rights_hardening"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "license_evidence",
        sa.Column(
            "decision_sequence",
            sa.BigInteger(),
            sa.Identity(always=True),
            nullable=False,
        ),
    )
    op.create_unique_constraint(
        "uq_license_evidence_document_version_decision_sequence",
        "license_evidence",
        ["document_version_id", "decision_sequence"],
    )
    op.alter_column(
        "license_evidence",
        "permitted_operations",
        existing_type=sa.JSON(),
        type_=JSONB(astext_type=sa.Text()),
        postgresql_using="permitted_operations::jsonb",
        nullable=False,
    )
    op.create_index(
        "ix_license_evidence_document_version_decision",
        "license_evidence",
        ["document_version_id", "decision_sequence"],
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION license_operations_satisfy(p_operations jsonb)
        RETURNS boolean
        LANGUAGE sql
        IMMUTABLE
        AS $$
          SELECT p_operations IS NOT NULL
             AND jsonb_typeof(p_operations) = 'array'
             AND NOT EXISTS (
               SELECT 1
               FROM jsonb_array_elements(p_operations) AS item(value)
               WHERE jsonb_typeof(item.value) IS DISTINCT FROM 'string'
             )
             AND p_operations ?& ARRAY['store', 'normalize', 'embed', 'retrieve', 'cite']
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION latest_license_evidence_is_eligible(p_version_id uuid)
        RETURNS boolean
        LANGUAGE sql
        STABLE
        AS $$
          WITH latest AS (
            SELECT le.*
            FROM license_evidence AS le
            WHERE le.document_version_id = p_version_id
            ORDER BY le.decision_sequence DESC
            LIMIT 1
          )
          SELECT EXISTS (
            SELECT 1
            FROM latest AS le
            WHERE le.review_outcome = 'approved_for_kb'
              AND license_operations_satisfy(le.permitted_operations)
          )
        $$
        """
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_hardened_rights_gate()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
          version_id uuid;
          latest license_evidence%ROWTYPE;
        BEGIN
          IF TG_TABLE_NAME = 'document_versions' THEN
            version_id := NEW.document_version_id;
          ELSIF TG_TABLE_NAME = 'license_evidence' THEN
            IF TG_OP = 'DELETE' THEN
              version_id := OLD.document_version_id;
            ELSE
              version_id := NEW.document_version_id;
            END IF;
          ELSE
            IF TG_OP = 'DELETE' THEN
              RETURN OLD;
            END IF;
            RETURN NEW;
          END IF;

          SELECT le.*
          INTO latest
          FROM license_evidence AS le
          WHERE le.document_version_id = version_id
          ORDER BY le.decision_sequence DESC
          LIMIT 1;

          IF EXISTS (
            SELECT 1
            FROM document_versions AS dv
            JOIN documents AS d ON d.document_id = dv.document_id
            JOIN sources AS s ON s.source_id = d.source_id
            WHERE dv.document_version_id = version_id
              AND dv.ingestion_eligible
              AND (
                dv.synthetic_fixture
                OR dv.source_kind = 'synthetic_fixture'
                OR s.synthetic_fixture
                OR s.source_kind = 'synthetic_fixture'
                OR s.license_status IS DISTINCT FROM 'approved_for_kb'
                OR NOT s.ingestion_eligible
                OR dv.license_status IS DISTINCT FROM 'approved_for_kb'
                OR dv.license_evidence_url IS NULL
                OR latest IS NULL
                OR latest.review_outcome IS DISTINCT FROM 'approved_for_kb'
                OR NOT license_operations_satisfy(latest.permitted_operations)
              )
          ) THEN
            RAISE EXCEPTION 'latest rights decision or permitted operations do not authorize ingestion';
          END IF;

          IF TG_OP = 'DELETE' THEN
            RETURN OLD;
          END IF;
          RETURN NEW;
        END
        $$
        """
    )


def downgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_hardened_rights_gate()
        RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE version_id uuid; latest license_evidence%ROWTYPE;
        BEGIN
          IF TG_TABLE_NAME = 'document_versions' THEN version_id := NEW.document_version_id;
          ELSIF TG_TABLE_NAME = 'license_evidence' THEN
            IF TG_OP = 'DELETE' THEN version_id := OLD.document_version_id;
            ELSE version_id := NEW.document_version_id;
            END IF;
          ELSE
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
          END IF;
          SELECT le.* INTO latest
          FROM license_evidence AS le
          WHERE le.document_version_id = version_id
          ORDER BY le.reviewed_at DESC, le.license_evidence_id DESC
          LIMIT 1;
          IF EXISTS (
            SELECT 1
            FROM document_versions AS dv
            JOIN documents AS d ON d.document_id = dv.document_id
            JOIN sources AS s ON s.source_id = d.source_id
            WHERE dv.document_version_id = version_id
              AND dv.ingestion_eligible
              AND (
                dv.synthetic_fixture
                OR dv.source_kind = 'synthetic_fixture'
                OR s.synthetic_fixture
                OR s.source_kind = 'synthetic_fixture'
                OR s.license_status <> 'approved_for_kb'
                OR NOT s.ingestion_eligible
                OR dv.license_status <> 'approved_for_kb'
                OR dv.license_evidence_url IS NULL
                OR latest IS NULL
                OR latest.review_outcome <> 'approved_for_kb'
                OR NOT (latest.permitted_operations ?& ARRAY['store','normalize','embed','retrieve','cite'])
              )
          ) THEN
            RAISE EXCEPTION 'latest rights decision or permitted operations do not authorize ingestion';
          END IF;
          IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
          RETURN NEW;
        END $$
        """
    )
    op.execute("DROP FUNCTION IF EXISTS latest_license_evidence_is_eligible(uuid)")
    op.execute("DROP FUNCTION IF EXISTS license_operations_satisfy(jsonb)")
    op.drop_constraint(
        "uq_license_evidence_document_version_decision_sequence",
        "license_evidence",
        type_="unique",
    )
    op.drop_index(
        "ix_license_evidence_document_version_decision",
        table_name="license_evidence",
    )
    op.alter_column(
        "license_evidence",
        "permitted_operations",
        existing_type=JSONB(astext_type=sa.Text()),
        type_=sa.JSON(),
        postgresql_using="permitted_operations::json",
        nullable=False,
    )
    op.drop_column("license_evidence", "decision_sequence")
