"""Keep Gmail receipt time separate from ledger and transaction dates."""
from alembic import op
import sqlalchemy as sa

revision = "010_mail_time"
down_revision = "009_delivery"
tables = ("refunds", "statement_credits", "refund_activity")


def upgrade():
    for table in tables:
        op.add_column(table, sa.Column("gmail_received_at", sa.DateTime(timezone=True)))


def downgrade():
    for table in tables:
        op.drop_column(table, "gmail_received_at")
