"""Base configuration for all MTCG microservices."""

import os
import socket
from functools import lru_cache
from uuid import uuid4

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class BaseServiceSettings(BaseSettings):
    """Base settings for all MTCG microservices.

    Subclasses should override:
    - model_config (env_prefix, etc.)
    - Service-specific fields

    Example:
        class CatalogSettings(BaseServiceSettings):
            model_config = SettingsConfigDict(env_prefix="CATALOG_")
            scryfall_base_url: str = "https://api.scryfall.com"
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    # Database - reads from DATABASE_URL env var, with fallback for local development
    database_url: str = Field(
        default_factory=lambda: os.environ.get(
            "DATABASE_URL",
            "postgresql://__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg"
        ),
        description="PostgreSQL connection URL",
    )

    # NATS - reads from NATS_URL env var, with fallback for local development
    nats_url: str = Field(
        default_factory=lambda: os.environ.get("NATS_URL", "__REDACTADO_NATS_USER_PASS__//localhost:4222"),
        description="NATS connection URL",
    )
    nats_client_id: str | None = Field(
        default=None,
        description="NATS client ID (auto-generated if not set)",
    )

    # HTTP API - reads from API_HOST and API_PORT env vars
    api_host: str = Field(
        default_factory=lambda: os.environ.get("API_HOST", "0.0.0.0"),
        description="API host address",
    )
    api_port: int = Field(
        default_factory=lambda: int(os.environ.get("API_PORT", "8000")),
        description="API port",
    )

    # Logging - reads from LOG_LEVEL env var
    log_level: str = Field(
        default_factory=lambda: os.environ.get("LOG_LEVEL", "INFO"),
        description="Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )

    # Database Connection Pool - reads from DB_* env vars
    db_pool_size: int = Field(
        default_factory=lambda: int(os.environ.get("DB_POOL_SIZE", "5")),
        description="Database connection pool size",
    )
    db_max_overflow: int = Field(
        default_factory=lambda: int(os.environ.get("DB_MAX_OVERFLOW", "10")),
        description="Database max overflow connections",
    )
    db_wait_timeout: float = Field(
        default_factory=lambda: float(os.environ.get("DB_WAIT_TIMEOUT", "30.0")),
        description="Database wait timeout in seconds",
    )
    db_wait_interval: float = Field(
        default_factory=lambda: float(os.environ.get("DB_WAIT_INTERVAL", "0.5")),
        description="Database wait interval in seconds",
    )

    # Shared secret para autenticación inter-servicio (BFF → downstream)
    # Vacío = sin validación (modo dev). En producción debe tener un valor.
    internal_api_secret: str = Field(
        default="",
        description="Shared secret for internal API authentication. Empty = skip validation (dev mode).",
    )

    # NATS Reconnection - reads from NATS_MAX_RECONNECT_ATTEMPTS env var
    nats_max_reconnect_attempts: int | None = Field(
        default_factory=lambda: int(os.environ.get("NATS_MAX_RECONNECT_ATTEMPTS", "-1")) if os.environ.get("NATS_MAX_RECONNECT_ATTEMPTS") is not None else None,
        description="NATS max reconnect attempts (None = infinite retries)",
    )
    nats_reconnect_wait_seconds: int = Field(
        default_factory=lambda: int(os.environ.get("NATS_RECONNECT_WAIT_SECONDS", "2")),
        description="NATS reconnect delay in seconds between attempts",
    )

    def get_nats_client_id(self, service_name: str = "service") -> str:
        """Get NATS client ID, generating if not set.

        Args:
            service_name: Name of the service (e.g., "catalog", "library")

        Returns:
            Unique client ID in format: {service_name}-service-{hostname}-{uuid}
        """
        if self.nats_client_id is None:
            hostname = socket.gethostname()
            return f"{service_name}-service-{hostname}-{uuid4().hex[:8]}"
        return self.nats_client_id


@lru_cache
def get_base_settings() -> BaseServiceSettings:
    """Get cached base settings instance.

    Note: Subclasses should have their own get_settings() function.
    """
    return BaseServiceSettings()
