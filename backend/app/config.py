"""Configuration from environment variables and Secret Manager fallback."""

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:root@localhost:5432/radiology",
        description="PostgreSQL connection string (async driver)",
    )

    # GCP
    GCP_PROJECT_ID: Optional[str] = Field(
        default=None,
        description="GCP project ID for Secret Manager and Vertex AI",
    )
    GCP_LOCATION: str = Field(
        default="us-central1",
        description="GCP region for Vertex AI",
    )

    # Storage buckets (used in later phases)
    CLOUD_STORAGE_BUCKET_AUDIO: Optional[str] = Field(
        default=None,
        description="GCS bucket for audio files",
    )
    CLOUD_STORAGE_BUCKET_REPORTS: Optional[str] = Field(
        default=None,
        description="GCS bucket for report PDFs",
    )

    # Auth (Phase 4)
    JWT_SECRET: str = Field(
        default="dev-secret-change-in-production-32chars",
        description="Secret key for JWT signing (use Secret Manager in production)",
    )
    JWT_ALGORITHM: str = Field(
        default="HS256",
        description="JWT signing algorithm",
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=30,
        description="Access token validity in minutes",
    )
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(
        default=7,
        description="Refresh token validity in days",
    )

    # CORS
    CORS_ORIGINS: str = Field(
        default="http://localhost:3000,http://localhost:5173",
        description="Comma-separated allowed origins",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS_ORIGINS into a list of origins."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def database_url_sync(self) -> str:
        """Sync database URL for Alembic migrations (psycopg2 driver)."""
        url = self.DATABASE_URL
        if "postgresql+asyncpg://" in url:
            return url.replace("postgresql+asyncpg://", "postgresql://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


def try_load_database_url_from_secret_manager() -> Optional[str]:
    """
    Attempt to load DATABASE_URL from Secret Manager when running on GCP.
    Returns None if not on GCP or secret doesn't exist.
    """
    try:
        from google.cloud import secretmanager

        settings = get_settings()
        if not settings.GCP_PROJECT_ID:
            return None

        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{settings.GCP_PROJECT_ID}/secrets/db-url/versions/latest"
        response = client.access_secret_version(request={"name": name})
        value = response.payload.data.decode("UTF-8")
        # Ensure async driver for SQLAlchemy
        if value.startswith("postgresql://") and "asyncpg" not in value:
            value = value.replace("postgresql://", "postgresql+asyncpg://", 1)
        return value or None
    except Exception:
        return None

