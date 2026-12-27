"""Owner-scoped, encrypted Gmail evidence and coalesced reconciliation jobs."""

from alembic import op

revision = "011_mail_jobs"
down_revision = "010_mail_time"


def upgrade():
    op.execute("""CREATE TABLE mail_events (
        user_id uuid NOT NULL REFERENCES gmail_links(user_id) ON DELETE CASCADE,
        source_hash bytea NOT NULL,
        received_at timestamptz NOT NULL,
        payload bytea NOT NULL,
        PRIMARY KEY(user_id, source_hash))""")
    op.execute("CREATE INDEX mail_events_age ON mail_events(received_at)")
    op.execute("""CREATE TABLE mail_jobs (
        user_id uuid PRIMARY KEY REFERENCES gmail_links(user_id) ON DELETE CASCADE,
        available_at timestamptz NOT NULL DEFAULT now(),
        attempts smallint NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 6))""")
    op.execute("CREATE INDEX mail_jobs_due ON mail_jobs(available_at) WHERE attempts<6")
    for table in ("mail_jobs", "mail_events"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("mail_jobs")
    op.drop_table("mail_events")
