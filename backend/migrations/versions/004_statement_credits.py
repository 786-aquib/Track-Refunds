"""Store only user-confirmed credits from statement imports."""
from alembic import op

revision = "004_statement_credits"
down_revision = "003_confirmation"


def upgrade():
    op.execute("ALTER TABLE refunds ADD CONSTRAINT refund_owner UNIQUE(user_id,id)")
    op.execute("""
        CREATE TABLE statement_credits (
            user_id uuid NOT NULL,
            refund_id uuid NOT NULL,
            bank_reference text NOT NULL,
            posted_on date NOT NULL,
            amount_paise bigint NOT NULL CHECK (amount_paise > 0),
            PRIMARY KEY (user_id, bank_reference),
            FOREIGN KEY (user_id, refund_id) REFERENCES refunds(user_id, id)
        )
    """)
    op.create_index("credits_by_refund", "statement_credits", ["user_id", "refund_id"])
    op.execute("ALTER TABLE statement_credits ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("statement_credits")
    op.drop_constraint("refund_owner", "refunds")
