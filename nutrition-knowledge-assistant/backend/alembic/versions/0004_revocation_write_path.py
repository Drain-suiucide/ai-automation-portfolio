"""allow rights revocation writes and atomically disable eligibility

Revision ID: 0004_revocation_write_path
Revises: 0003_license_evidence_jsonb_sequence
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_revocation_write_path"
down_revision: str | None = "0003_license_evidence_jsonb_sequence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS enforce_hardened_rights_gate_evidence ON license_evidence")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION revoke_ineligible_version_after_evidence_change()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $$
        DECLARE
          version_id uuid;
        BEGIN
          IF TG_OP = 'DELETE' THEN
            version_id := OLD.document_version_id;
          ELSE
            version_id := NEW.document_version_id;
          END IF;

          UPDATE document_versions AS dv
          SET ingestion_eligible = false,
              is_active = false,
              eligibility_reason = 'latest license decision does not authorize ingestion'
          WHERE dv.document_version_id = version_id
            AND (
              NOT EXISTS (
                SELECT 1
                FROM license_evidence AS le
                WHERE le.document_version_id = version_id
              )
              OR NOT EXISTS (
                SELECT 1
                FROM license_evidence AS le
                WHERE le.document_version_id = version_id
                  AND le.decision_sequence = (
                    SELECT max(latest.decision_sequence)
                    FROM license_evidence AS latest
                    WHERE latest.document_version_id = version_id
                  )
                  AND le.review_outcome = 'approved_for_kb'
                  AND license_operations_satisfy(le.permitted_operations)
              )
            );

          IF TG_OP = 'DELETE' THEN
            RETURN OLD;
          END IF;
          RETURN NEW;
        END
        $$
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER revoke_ineligible_version_after_evidence_change
        AFTER INSERT OR UPDATE OR DELETE ON license_evidence
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION revoke_ineligible_version_after_evidence_change()
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS revoke_ineligible_version_after_evidence_change ON license_evidence"
    )
    op.execute("DROP FUNCTION IF EXISTS revoke_ineligible_version_after_evidence_change()")
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER enforce_hardened_rights_gate_evidence
        AFTER INSERT OR UPDATE OR DELETE ON license_evidence
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION enforce_hardened_rights_gate()
        """
    )
