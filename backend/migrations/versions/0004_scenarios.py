"""Owner-scoped aggregate snapshots independent of customer records."""

from alembic import op

revision = "0004_scenarios"
down_revision = "0003_calling"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE scenarios (
            id uuid PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            campaign_id uuid,
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
            created_at timestamptz NOT NULL,
            model_version text NOT NULL,
            ranking_revision integer NOT NULL CHECK (ranking_revision>=0),
            inputs jsonb NOT NULL,
            results jsonb NOT NULL,
            FOREIGN KEY(campaign_id,owner_id) REFERENCES campaigns(id,owner_id)
                ON DELETE SET NULL (campaign_id)
        );
        CREATE INDEX scenarios_owner_recent ON scenarios(owner_id,created_at DESC,id DESC);
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM scenarios) THEN
                RAISE EXCEPTION 'Preserve saved scenarios; use an application rollback';
            END IF;
        END $$;
        DROP TABLE scenarios;
    """)
