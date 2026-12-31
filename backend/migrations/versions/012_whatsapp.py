"""One verified chat per profile. No raw numbers, messages or tokens."""
from alembic import op

revision = "012_whatsapp"
down_revision = "011_mail_jobs"


def upgrade():
    op.execute("""CREATE TABLE whatsapp_links (
        user_id uuid PRIMARY KEY REFERENCES profiles(user_id) ON DELETE CASCADE,
        sender_hash bytea NOT NULL,
        code_hash bytea,
        expires timestamptz NOT NULL,
        linked_at timestamptz,
        CHECK ((linked_at IS NULL) = (code_hash IS NOT NULL)))""")
    op.execute("CREATE UNIQUE INDEX whatsapp_active ON whatsapp_links(sender_hash) WHERE linked_at IS NOT NULL")
    op.execute("ALTER TABLE whatsapp_links ENABLE ROW LEVEL SECURITY")
    op.execute("""CREATE TABLE whatsapp_inbox (
        event_hash bytea PRIMARY KEY, expires timestamptz NOT NULL DEFAULT now()+interval '1 day')""")
    op.execute("ALTER TABLE whatsapp_inbox ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("whatsapp_inbox")
    op.drop_table("whatsapp_links")
