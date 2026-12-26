"""Encrypted mailbox connection and review cache. No email bodies."""

from alembic import op

revision = "006_gmail"
down_revision = "005_merchant_vectors"


def upgrade():
    op.execute("""
        CREATE TABLE gmail_links(
            user_id uuid PRIMARY KEY,
            connection_id uuid NOT NULL DEFAULT gen_random_uuid(),
            secret bytea NOT NULL,
            monitoring boolean NOT NULL DEFAULT false,
            synced_at timestamptz,
            next_scan timestamptz NOT NULL DEFAULT now(),
            problem text,
            report bytea
        )
    """)
    op.execute("ALTER TABLE gmail_links ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE TABLE gmail_auth(
            user_id uuid PRIMARY KEY,
            ticket uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(),
            state uuid UNIQUE,
            challenge bytea,
            expires timestamptz NOT NULL DEFAULT now()+interval '10 minutes'
        )
    """)
    op.execute("ALTER TABLE gmail_auth ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("gmail_auth")
    op.drop_table("gmail_links")
