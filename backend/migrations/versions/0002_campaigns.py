"""Campaigns, reviewed imports, immutable rankings and command receipts."""

from alembic import op

revision = "0002_campaigns"
down_revision = "0001_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE campaigns (
            id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
            budget_minor bigint NOT NULL CHECK (budget_minor>=0),
            cost_per_call_minor bigint NOT NULL CHECK (cost_per_call_minor>0),
            daily_capacity integer NOT NULL CHECK (daily_capacity>0),
            start_date date NOT NULL, duration_days integer NOT NULL CHECK (duration_days>0),
            time_zone text NOT NULL, value_per_subscription_minor bigint NOT NULL CHECK (value_per_subscription_minor>=0),
            charge_failed_calls boolean NOT NULL, retry_interval_days integer NOT NULL CHECK (retry_interval_days>0),
            max_attempts integer NOT NULL CHECK (max_attempts>0),
            state text NOT NULL DEFAULT 'Draft' CHECK (state IN ('Draft','Validated','Scored','Active','Paused','Completed','Archived')),
            revision integer NOT NULL DEFAULT 0 CHECK (revision>=0), current_import_id uuid,
            model_version text, scored_at timestamptz,
            reserved_minor bigint NOT NULL DEFAULT 0 CHECK (reserved_minor>=0),
            spent_minor bigint NOT NULL DEFAULT 0 CHECK (spent_minor>=0),
            created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL,
            CHECK (reserved_minor+spent_minor<=budget_minor), UNIQUE(id,owner_id)
        );
        CREATE INDEX campaigns_owner_recent ON campaigns(owner_id,updated_at DESC,id DESC);
        CREATE TABLE imports (
            id uuid PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL,
            campaign_revision integer NOT NULL, model_version text NOT NULL, schema_id text NOT NULL,
            counts jsonb NOT NULL, warnings jsonb NOT NULL, accepted boolean NOT NULL DEFAULT false,
            expires_at timestamptz, created_at timestamptz NOT NULL,
            FOREIGN KEY(campaign_id,owner_id) REFERENCES campaigns(id,owner_id) ON DELETE CASCADE,
            UNIQUE(id,campaign_id,owner_id)
        );
        CREATE INDEX imports_expiry ON imports(expires_at) WHERE accepted=false;
        ALTER TABLE campaigns ADD CONSTRAINT current_import_scope
            FOREIGN KEY(current_import_id,id,owner_id) REFERENCES imports(id,campaign_id,owner_id)
            DEFERRABLE INITIALLY DEFERRED;
        CREATE TABLE leads (
            id uuid PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL, import_id uuid NOT NULL,
            customer_id text COLLATE "C" NOT NULL, features jsonb NOT NULL,
            FOREIGN KEY(import_id,campaign_id,owner_id) REFERENCES imports(id,campaign_id,owner_id) ON DELETE CASCADE,
            UNIQUE(import_id,customer_id), UNIQUE(id,campaign_id,owner_id)
        );
        CREATE INDEX leads_campaign ON leads(campaign_id,owner_id);
        CREATE TABLE import_errors (
            id bigserial PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL, import_id uuid NOT NULL,
            record_number integer NOT NULL, column_name text NOT NULL, code text NOT NULL, hint text NOT NULL,
            FOREIGN KEY(import_id,campaign_id,owner_id) REFERENCES imports(id,campaign_id,owner_id) ON DELETE CASCADE
        );
        CREATE INDEX import_errors_page ON import_errors(import_id,id);
        CREATE TABLE predictions (
            lead_id uuid PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL,
            raw_score double precision NOT NULL CHECK (raw_score>'-Infinity'::float8 AND raw_score<'Infinity'::float8),
            probability double precision NOT NULL CHECK (probability>=0 AND probability<=1),
            rank integer NOT NULL CHECK (rank>0), model_version text NOT NULL,
            FOREIGN KEY(lead_id,campaign_id,owner_id) REFERENCES leads(id,campaign_id,owner_id) ON DELETE CASCADE,
            UNIQUE(campaign_id,rank)
        );
        CREATE TABLE command_receipts (
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            operation text NOT NULL, request_key text NOT NULL, input_digest text NOT NULL,
            result jsonb NOT NULL, expires_at timestamptz NOT NULL,
            PRIMARY KEY(owner_id,operation,request_key)
        );
        CREATE INDEX command_receipts_expiry ON command_receipts(expires_at);
    """)


def downgrade() -> None:
    op.execute("""
        ALTER TABLE campaigns DROP CONSTRAINT current_import_scope;
        DROP TABLE command_receipts,predictions,import_errors,leads,imports,campaigns
    """)
