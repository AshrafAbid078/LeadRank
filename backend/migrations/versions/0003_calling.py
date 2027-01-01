"""Calling lifecycle, immutable assignments, signed ledger and resumable outcome imports."""

from alembic import op

revision = "0003_calling"
down_revision = "0002_campaigns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE campaigns ADD COLUMN activated_at timestamptz,
            ADD COLUMN completed_at timestamptz, ADD COLUMN completion_reason text
                CHECK (completion_reason IN ('end_date_reached','budget_exhausted','no_eligible_leads','closed_by_user'));
        CREATE TABLE daily_lists (
            id uuid PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL,
            local_date date NOT NULL, capacity_snapshot integer NOT NULL CHECK (capacity_snapshot>0),
            cost_snapshot_minor bigint NOT NULL CHECK (cost_snapshot_minor>0), created_at timestamptz NOT NULL,
            FOREIGN KEY(campaign_id,owner_id) REFERENCES campaigns(id,owner_id) ON DELETE CASCADE,
            UNIQUE(campaign_id,local_date), UNIQUE(id,campaign_id,owner_id),
            UNIQUE(id,campaign_id,owner_id,local_date)
        );
        CREATE TABLE attempts (
            id uuid PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL, list_id uuid NOT NULL,
            lead_id uuid NOT NULL, listed_on date NOT NULL, slot integer NOT NULL CHECK (slot>0),
            attempt_sequence integer NOT NULL CHECK (attempt_sequence>0), revision integer NOT NULL DEFAULT 0 CHECK(revision>=0),
            status text NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','settled')),
            outcome text CHECK(outcome IN ('subscribed','not_subscribed','no_response','call_failed','not_contacted')),
            occurred_on date, charge_minor bigint NOT NULL DEFAULT 0 CHECK(charge_minor>=0),
            created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL,
            FOREIGN KEY(list_id,campaign_id,owner_id,listed_on) REFERENCES daily_lists(id,campaign_id,owner_id,local_date) ON DELETE CASCADE,
            FOREIGN KEY(lead_id,campaign_id,owner_id) REFERENCES leads(id,campaign_id,owner_id) ON DELETE CASCADE,
            CHECK ((status='pending')=(outcome IS NULL)), CHECK ((status='pending')=(occurred_on IS NULL)),
            CHECK ((status='pending' AND revision=0 AND charge_minor=0) OR (status='settled' AND revision>0)),
            UNIQUE(list_id,lead_id), UNIQUE(list_id,slot), UNIQUE(id,campaign_id,owner_id),
            UNIQUE(id,campaign_id,owner_id,lead_id)
        );
        CREATE UNIQUE INDEX one_pending_attempt ON attempts(campaign_id,lead_id) WHERE status='pending';
        CREATE INDEX attempts_history ON attempts(campaign_id,owner_id,lead_id,listed_on DESC);
        CREATE TABLE lead_call_state (
            lead_id uuid PRIMARY KEY, campaign_id uuid NOT NULL, owner_id uuid NOT NULL,
            used_attempts integer NOT NULL DEFAULT 0 CHECK(used_attempts>=0), last_outcome text,
            last_occurred_on date, terminal boolean NOT NULL DEFAULT false, history_warning boolean NOT NULL DEFAULT false,
            latest_attempt_id uuid, outstanding_attempt_id uuid,
            FOREIGN KEY(lead_id,campaign_id,owner_id) REFERENCES leads(id,campaign_id,owner_id) ON DELETE CASCADE,
            FOREIGN KEY(latest_attempt_id,campaign_id,owner_id,lead_id) REFERENCES attempts(id,campaign_id,owner_id,lead_id) DEFERRABLE INITIALLY DEFERRED,
            FOREIGN KEY(outstanding_attempt_id,campaign_id,owner_id,lead_id) REFERENCES attempts(id,campaign_id,owner_id,lead_id) DEFERRABLE INITIALLY DEFERRED
        );
        CREATE INDEX call_state_campaign ON lead_call_state(campaign_id,owner_id);
        CREATE TABLE outcome_revisions (
            attempt_id uuid NOT NULL, campaign_id uuid NOT NULL, owner_id uuid NOT NULL,
            revision integer NOT NULL CHECK(revision>0), outcome text NOT NULL,
            occurred_on date NOT NULL, charge_minor bigint NOT NULL CHECK(charge_minor>=0), changed_at timestamptz NOT NULL,
            PRIMARY KEY(attempt_id,revision),
            FOREIGN KEY(attempt_id,campaign_id,owner_id) REFERENCES attempts(id,campaign_id,owner_id) ON DELETE CASCADE
        );
        CREATE TABLE budget_entries (
            id bigserial PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL, attempt_id uuid NOT NULL,
            revision integer NOT NULL CHECK(revision>=0), kind text NOT NULL CHECK(kind IN ('reservation','settlement','correction')),
            reserved_delta_minor bigint NOT NULL, spent_delta_minor bigint NOT NULL, created_at timestamptz NOT NULL,
            FOREIGN KEY(attempt_id,campaign_id,owner_id) REFERENCES attempts(id,campaign_id,owner_id) ON DELETE CASCADE,
            UNIQUE(attempt_id,revision), CHECK ((kind='reservation')=(revision=0)),
            CHECK (kind<>'reservation' OR (reserved_delta_minor>0 AND spent_delta_minor=0))
        );
        CREATE INDEX budget_entries_page ON budget_entries(campaign_id,owner_id,id);
        CREATE TABLE outcome_imports (
            id uuid PRIMARY KEY, owner_id uuid NOT NULL, campaign_id uuid NOT NULL, request_key text NOT NULL,
            file_digest text NOT NULL, created_at timestamptz NOT NULL,
            FOREIGN KEY(campaign_id,owner_id) REFERENCES campaigns(id,owner_id) ON DELETE CASCADE,
            UNIQUE(campaign_id,request_key), UNIQUE(id,campaign_id,owner_id)
        );
        CREATE TABLE outcome_import_rows (
            import_id uuid NOT NULL, campaign_id uuid NOT NULL, owner_id uuid NOT NULL,
            record_number integer NOT NULL CHECK(record_number BETWEEN 2 AND 50001),
            payload jsonb, status text NOT NULL CHECK(status IN ('pending','accepted','unchanged','rejected')),
            result jsonb, PRIMARY KEY(import_id,record_number),
            FOREIGN KEY(import_id,campaign_id,owner_id) REFERENCES outcome_imports(id,campaign_id,owner_id) ON DELETE CASCADE
        );
    """)


def downgrade() -> None:
    op.execute("""
        DO $$ BEGIN
          IF EXISTS(SELECT 1 FROM campaigns WHERE activated_at IS NOT NULL)
             OR EXISTS(SELECT 1 FROM daily_lists) OR EXISTS(SELECT 1 FROM outcome_imports) THEN
            RAISE EXCEPTION 'Cannot downgrade calling history; retain schema 0003 and use an owner-approved recovery plan';
          END IF;
        END $$;
        DROP TABLE outcome_import_rows,outcome_imports,budget_entries,outcome_revisions,lead_call_state,attempts,daily_lists;
        ALTER TABLE campaigns DROP COLUMN activated_at, DROP COLUMN completed_at, DROP COLUMN completion_reason
    """)
