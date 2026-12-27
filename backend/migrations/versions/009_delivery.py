"""Leased scans and opt-in notification outbox."""
from alembic import op

revision = "009_delivery"
down_revision = "008_automation"


def upgrade():
    op.execute("""ALTER TABLE gmail_links ADD COLUMN sync_lease uuid,
        ADD COLUMN lease_until timestamptz, ADD COLUMN failures integer NOT NULL DEFAULT 0""")
    op.execute("CREATE INDEX gmail_due ON gmail_links(next_scan) WHERE monitoring")
    op.execute("""CREATE TABLE push_devices (
        digest text PRIMARY KEY, user_id uuid NOT NULL REFERENCES gmail_links(user_id) ON DELETE CASCADE,
        token bytea NOT NULL, expires timestamptz NOT NULL)""")
    op.execute("CREATE INDEX push_owner ON push_devices(user_id)")
    op.execute("""CREATE TABLE push_jobs (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        digest text NOT NULL REFERENCES push_devices(digest) ON DELETE CASCADE,
        due timestamptz NOT NULL DEFAULT now(), created timestamptz NOT NULL DEFAULT now(),
        receipt text, attempts integer NOT NULL DEFAULT 0)""")
    op.execute("CREATE INDEX push_due ON push_jobs(due)")
    for table in ("push_jobs", "push_devices"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("push_jobs")
    op.drop_table("push_devices")
    op.drop_index("gmail_due", table_name="gmail_links")
    op.execute("ALTER TABLE gmail_links DROP sync_lease, DROP lease_until, DROP failures")
