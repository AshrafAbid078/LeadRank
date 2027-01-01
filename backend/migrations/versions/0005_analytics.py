"""Aggregate input quality, monitoring and pinned report snapshots."""

from alembic import op

revision = "0005_analytics"
down_revision = "0004_scenarios"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE imports ADD COLUMN quality jsonb;
        CREATE TABLE monitoring_snapshots (
            campaign_id uuid PRIMARY KEY,
            owner_id uuid NOT NULL,
            import_id uuid NOT NULL,
            model_version text NOT NULL,
            measured_at timestamptz NOT NULL,
            payload jsonb NOT NULL,
            FOREIGN KEY(import_id,campaign_id,owner_id) REFERENCES imports(id,campaign_id,owner_id) ON DELETE CASCADE
        );
        CREATE TABLE report_snapshots (
            id uuid PRIMARY KEY,
            campaign_id uuid NOT NULL,
            owner_id uuid NOT NULL,
            created_at timestamptz NOT NULL,
            payload jsonb NOT NULL,
            FOREIGN KEY(campaign_id,owner_id) REFERENCES campaigns(id,owner_id) ON DELETE CASCADE
        );
        CREATE INDEX reports_campaign_recent ON report_snapshots(campaign_id,owner_id,created_at DESC,id DESC);
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM report_snapshots) THEN
                RAISE EXCEPTION 'Preserve report snapshots; use an application rollback';
            END IF;
        END $$;
        DROP TABLE report_snapshots,monitoring_snapshots;
        ALTER TABLE imports DROP COLUMN quality;
    """)
