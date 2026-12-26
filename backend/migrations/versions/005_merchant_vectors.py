"""Merchant-only semantic index. Never store statement narrations."""

from alembic import op

revision = "005_merchant_vectors"
down_revision = "004_statement_credits"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""
        CREATE TABLE merchant_vectors (
            user_id uuid NOT NULL,
            refund_id uuid NOT NULL,
            embedding vector(384) NOT NULL,
            PRIMARY KEY(user_id,refund_id),
            FOREIGN KEY(user_id,refund_id) REFERENCES refunds(user_id,id) ON DELETE CASCADE
        )
    """)
    op.execute("ALTER TABLE merchant_vectors ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("merchant_vectors")
