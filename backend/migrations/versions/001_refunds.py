"""Track refund promises in INR, scoped to the authenticated owner."""
from alembic import op

revision = "001_refunds"
down_revision = None


def upgrade():
    op.execute("""
        CREATE TABLE refunds (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL,
            merchant text NOT NULL CHECK (btrim(merchant) <> ''),
            expected_paise bigint NOT NULL CHECK (expected_paise > 0),
            expected_by date,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.create_index("refunds_user_created", "refunds", ["user_id", "created_at"])
    op.execute("ALTER TABLE refunds ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("refunds")
