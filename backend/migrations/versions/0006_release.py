"""Additive retention metadata and safe request correlation."""

from alembic import op

revision = "0006_release"
down_revision = "0005_analytics"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE campaigns ADD COLUMN retention_expires_at timestamptz, ADD COLUMN data_purged_at timestamptz, ADD COLUMN purge_started_at timestamptz;
        ALTER TABLE audit_logs ADD COLUMN request_id text;
        UPDATE campaigns SET retention_expires_at=
           (CASE WHEN completion_reason='end_date_reached'
             THEN least(coalesce(completed_at,(start_date+duration_days)::timestamp AT TIME ZONE time_zone),
                       (start_date+duration_days)::timestamp AT TIME ZONE time_zone)
             ELSE coalesce(completed_at,updated_at) END)+interval '2160 hours'
           WHERE completed_at IS NOT NULL OR state='Completed';
        CREATE INDEX campaigns_retention ON campaigns(retention_expires_at,id) WHERE data_purged_at IS NULL;
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS(SELECT 1 FROM campaigns WHERE purge_started_at IS NOT NULL) THEN
                RAISE EXCEPTION 'Retention has run; preserve schema 0006 and use application rollback';
            END IF;
        END $$;
        DROP INDEX campaigns_retention;
        ALTER TABLE audit_logs DROP COLUMN request_id;
        ALTER TABLE campaigns DROP COLUMN data_purged_at,DROP COLUMN retention_expires_at,DROP COLUMN purge_started_at;
    """)
