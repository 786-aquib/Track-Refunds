"""User profiles, masked accounts, transactions and refund destinations."""
from alembic import op

revision = "002_ledger"
down_revision = "001_refunds"


def upgrade():
    op.execute("""
        CREATE TABLE profiles (
            user_id uuid PRIMARY KEY,
            display_name text NOT NULL CHECK (btrim(display_name) <> '')
        )
    """)
    op.execute("""
        CREATE TABLE accounts (
            user_id uuid NOT NULL,
            id uuid NOT NULL,
            institution text NOT NULL,
            kind text NOT NULL CHECK (kind IN ('bank','credit_card')),
            last_four text NOT NULL CHECK (last_four ~ '^[0-9]{4}$'),
            PRIMARY KEY (user_id, id)
        )
    """)
    op.execute("""
        CREATE TABLE transactions (
            user_id uuid NOT NULL,
            id uuid NOT NULL,
            account_id uuid NOT NULL,
            posted_on date NOT NULL,
            amount_paise bigint NOT NULL CHECK (amount_paise > 0),
            direction text NOT NULL CHECK (direction IN ('credit','debit')),
            description text NOT NULL,
            reference text,
            PRIMARY KEY (user_id, id),
            FOREIGN KEY (user_id, account_id) REFERENCES accounts(user_id, id)
        )
    """)
    op.execute("""
        ALTER TABLE refunds ADD COLUMN account_id uuid, ADD COLUMN reference text,
        ADD FOREIGN KEY (user_id, account_id) REFERENCES accounts(user_id, id)
    """)
    for table in ("profiles", "accounts", "transactions"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.execute("ALTER TABLE refunds DROP COLUMN reference, DROP COLUMN account_id")
    for table in ("transactions", "accounts", "profiles"):
        op.drop_table(table)
