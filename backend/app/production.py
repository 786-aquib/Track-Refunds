"""Bootstrap only the isolated Render schema before serving requests."""
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from app.auth import keys
from app.db import engine


def bootstrap():
    if not keys or engine.url.query.get("sslmode") not in {"require", "verify-full"}:
        raise RuntimeError("Configure Supabase auth and TLS before starting")
    with engine.connect() as db:
        role, schema = db.execute(text("SELECT current_user, current_schema()")).one()
        if (role, schema) != ("refundradar_api", "refundradar"):
            raise RuntimeError("Incorrect database role or schema")
        db.execute(text("SELECT pg_advisory_lock(75290143)"))
        try:
            command.upgrade(Config("alembic.ini"), "head")
        finally:
            db.execute(text("SELECT pg_advisory_unlock(75290143)"))


if __name__ == "__main__":
    bootstrap()
