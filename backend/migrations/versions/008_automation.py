"""Explicit Gmail opt-in and owner-scoped, reversible ledger events."""
from alembic import op

revision = "008_automation"
down_revision = "007_timeline"


def upgrade():
    op.execute("ALTER TABLE gmail_links ADD COLUMN automate_after timestamptz")
    op.execute("""
        CREATE TABLE refund_activity (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL,
            refund_id uuid NOT NULL,
            kind text NOT NULL CHECK (kind IN ('created','partial','completed')),
            merchant text NOT NULL,
            reference text NOT NULL,
            amount_paise bigint NOT NULL CHECK (amount_paise > 0),
            posted_on date NOT NULL,
            balance_paise bigint NOT NULL CHECK (balance_paise >= 0),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            read_at timestamptz,
            undone_at timestamptz,
            UNIQUE(user_id, reference)
        )
    """)
    op.execute("ALTER TABLE refund_activity ENABLE ROW LEVEL SECURITY")
    op.create_index("refund_activity_owner", "refund_activity", ["user_id", "created_at"])


def downgrade():
    op.drop_table("refund_activity")
    op.drop_column("gmail_links", "automate_after")
