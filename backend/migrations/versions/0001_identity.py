from alembic import op

revision = "0001_identity"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY,
            email text NOT NULL UNIQUE,
            password_hash text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE sessions (
            token_digest text PRIMARY KEY,
            owner_id uuid REFERENCES users(id) ON DELETE CASCADE,
            role text NOT NULL CHECK (role IN ('anonymous','registered','demo')),
            created_at timestamptz NOT NULL,
            expires_at timestamptz NOT NULL,
            last_seen_at timestamptz NOT NULL,
            CHECK ((role = 'registered') = (owner_id IS NOT NULL))
        );
        CREATE INDEX sessions_owner ON sessions(owner_id);
        CREATE INDEX sessions_expiry ON sessions(expires_at);
        CREATE TABLE reset_tokens (
            digest text PRIMARY KEY,
            owner_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at timestamptz NOT NULL,
            consumed_at timestamptz
        );
        CREATE INDEX reset_owner ON reset_tokens(owner_id);
        CREATE TABLE audit_logs (
            id uuid PRIMARY KEY,
            actor_id uuid REFERENCES users(id) ON DELETE SET NULL,
            action text NOT NULL,
            object_id uuid,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX audit_expiry ON audit_logs(created_at)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE audit_logs, reset_tokens, sessions, users")
