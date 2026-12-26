"""Keep confirmed lifecycle evidence separate from ephemeral mailbox suggestions."""

from alembic import op

revision = "007_timeline"
down_revision = "006_gmail"


def upgrade():
    op.execute("""ALTER TABLE refunds ADD COLUMN initiated_on date,
        ADD COLUMN milestones jsonb NOT NULL DEFAULT '{}'::jsonb,
        ADD COLUMN manual_log jsonb NOT NULL DEFAULT '[]'::jsonb""")
    op.execute("ALTER TABLE statement_credits ADD COLUMN source text")


def downgrade():
    op.execute("ALTER TABLE statement_credits DROP COLUMN source")
    op.execute(
        "ALTER TABLE refunds DROP COLUMN initiated_on, DROP COLUMN milestones, DROP COLUMN manual_log"
    )
