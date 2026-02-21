"""Shared database models for MTCG microservices."""

from mtcg_common.db.models import Base, OutboxEvent, ProcessedEvent, OutboxPoison
from mtcg_common.db.catalog import (
    Game,
    GameFormat,
    CatalogItem,
    CatalogItemExternalId,
)

# Note: CatalogEmbedding is NOT exported here because it requires pgvector
# Services that need it (Catalog, Vector) should define it locally with the Vector type

__all__ = [
    # Shared infrastructure models
    "Base",
    "OutboxEvent",
    "ProcessedEvent",
    "OutboxPoison",
    # Catalog models (shared across services)
    "Game",
    "GameFormat",
    "CatalogItem",
    "CatalogItemExternalId",
]
