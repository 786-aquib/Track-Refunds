"""Allow owners to record a cumulative amount received."""
from alembic import op

revision = "003_confirmation"
down_revision = "002_ledger"


def upgrade():
    op.execute("""ALTER TABLE refunds ADD COLUMN received_paise bigint DEFAULT 0 NOT NULL
                  CHECK (received_paise BETWEEN 0 AND expected_paise)""")


def downgrade():
    op.drop_column("refunds", "received_paise")
