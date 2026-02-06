"""Base configuration for all MTCG microservices."""

import socket
from functools import lru_cache
from uuid import uuid4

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

    # Database
    database_url: str = "postgresql://__REDACTADO_URL_CON_CREDENCIAL_DE_MICROSERVICES_SEAR__@localhost:5432/mtcg"

    # NATS
    nats_url: str = "__REDACTADO_NATS_USER_PASS__//localhost:4222"
    nats_client_id: str | None = None  # Auto-generated if not set

    # HTTP API
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Logging
    log_level: str = "INFO"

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
