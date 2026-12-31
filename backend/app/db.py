from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, create_engine, make_url
from sqlalchemy.pool import NullPool


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_ignore_empty=True,
        extra="ignore",
    )
    whatsapp_link_key: SecretStr | None = None
    whatsapp_verify_token: SecretStr | None = None
    whatsapp_app_secret: SecretStr | None = None
    whatsapp_phone_id: str | None = None
    whatsapp_test_sender: SecretStr | None = None
    whatsapp_access_token: SecretStr | None = None
    whatsapp_graph_version: str | None = None
    expo_access_token: SecretStr | None = None
    push_encryption_key: SecretStr | None = None
    ops_metrics_token: SecretStr | None = None
    postgres_password: SecretStr | None = None
    database_url: SecretStr | None = None
    supabase_url: str | None = None
    google_api_key: SecretStr | None = None
    gmail_client_id: str | None = None
    gmail_client_secret: SecretStr | None = None
    gmail_encryption_key: SecretStr | None = None
    gmail_origin: str = "http://127.0.0.1:8000"
    qdrant_url: str | None = None
    qdrant_api_key: SecretStr | None = None
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str = "https://cloud.langfuse.com"
    gemini_model: str = "gemini-3.1-flash-lite"

    def connection_url(self) -> URL:
        if self.database_url:
            return make_url(self.database_url.get_secret_value()).set(drivername="postgresql+psycopg")
        if not self.postgres_password:
            raise RuntimeError("Configure POSTGRES_PASSWORD or DATABASE_URL")
        return URL.create(
            "postgresql+psycopg",
            username="refundradar",
            password=self.postgres_password.get_secret_value(),
            host="127.0.0.1",
            port=54329,
            database="refundradar",
        )


settings = Settings()
engine = create_engine(
    settings.connection_url(),
    poolclass=NullPool,
    connect_args={"connect_timeout": 5, "prepare_threshold": None},
)

if settings.database_url and engine.url.username and engine.url.username.split(".")[0] == "refundradar_api":
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def private_schema(connection, _):
        # Session pooler only. Never fall back to tables in public.
        with connection.cursor() as cursor:
            cursor.execute("SET search_path TO refundradar, extensions")
        connection.commit()
