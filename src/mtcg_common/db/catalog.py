"""Shared SQLAlchemy models for Catalog tables.

These models are owned by Catalog Service but shared with other services
(Search, Vector, BFF) that need read-only access to catalog data.

Models included:
- Game: TCG types (MTG, Pokémon, Yu-Gi-Oh!, Lairen)
- GameFormat: Play formats for each game (Commander, Standard, etc.)
- CatalogItem: Global card repository
- CatalogItemExternalId: External IDs (Scryfall, TCGPlayer, etc.)

Note: CatalogEmbedding is NOT included here because it requires pgvector.
Services that need embeddings (Catalog, Vector) define it locally.
"""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from mtcg_common.db.models import Base


def utc_now() -> datetime:
    """Return current UTC datetime (timezone-aware)."""
    return datetime.now(UTC)


class Game(Base):
    """Game table - TCG types (MTG, Pokémon, Yu-Gi-Oh!, Lairen).

    Maps to: game
    """

    __tablename__ = "game"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # Relationships (only for Catalog Service which owns the data)
    formats: Mapped[list["GameFormat"]] = relationship(
        "GameFormat", back_populates="game", lazy="raise"
    )


class GameFormat(Base):
    """Game format table - play formats for each game (Commander, Standard, etc.).

    Maps to: game_format
    """

    __tablename__ = "game_format"
    __table_args__ = (
        UniqueConstraint("game_id", "code", name="uq_game_format"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    game_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("game.id"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False)  # 'commander', 'standard', etc.
    name: Mapped[str] = mapped_column(String(100), nullable=False)  # 'Commander', 'Standard', etc.
    ruleset_version: Mapped[str | None] = mapped_column(String(20))
    constraints: Mapped[dict] = mapped_column(JSONB, default=dict)  # deck size, card limits, etc.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # Relationships (only for Catalog Service which owns the data)
    game: Mapped["Game"] = relationship("Game", back_populates="formats", lazy="raise")


class CatalogItem(Base):
    """Catalog item table - global card repository.

    This is the canonical model that matches the database schema.
    All services should import this model instead of defining their own.

    Maps to: catalog_item
    """

    __tablename__ = "catalog_item"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    game_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)

    # Card identification
    canonical_name: Mapped[str] = mapped_column(String(300), nullable=False)
    set_code: Mapped[str] = mapped_column(String(20), nullable=False)
    set_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    collector_number: Mapped[str] = mapped_column(String(20), nullable=False)

    # Multilingual printed names (populated by import-translations CLI command)
    printed_name_es: Mapped[str | None] = mapped_column(String(300), nullable=True)
    printed_name_fr: Mapped[str | None] = mapped_column(String(300), nullable=True)
    printed_name_it: Mapped[str | None] = mapped_column(String(300), nullable=True)
    printed_name_pt: Mapped[str | None] = mapped_column(String(300), nullable=True)
    printed_name_de: Mapped[str | None] = mapped_column(String(300), nullable=True)

    # Card details
    rarity: Mapped[str | None] = mapped_column(String(20))
    type_line: Mapped[str | None] = mapped_column(String(300))
    oracle_text: Mapped[str | None] = mapped_column(Text)
    mana_cost: Mapped[str | None] = mapped_column(String(100))
    cmc: Mapped[float | None] = mapped_column(Numeric(10, 2))

    # Game-specific attributes (flexible schema)
    attributes: Mapped[dict] = mapped_column(JSONB, default=dict)

    # Images
    image_uri: Mapped[str | None] = mapped_column(Text)
    image_uri_small: Mapped[str | None] = mapped_column(Text)

    # Metadata
    released_at: Mapped[date | None] = mapped_column(Date)
    is_reprint: Mapped[bool] = mapped_column(Boolean, default=False)
    is_digital: Mapped[bool] = mapped_column(Boolean, default=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # Unique constraint and indexes
    __table_args__ = (
        UniqueConstraint("game_id", "set_code", "collector_number", name="uq_catalog_item"),
        # Functional index for case-insensitive prefix searches in autocomplete
        # text_pattern_ops enables LIKE 'prefix%' optimization
        Index(
            "idx_catalog_item_canonical_name_lower",
            text("lower(canonical_name) text_pattern_ops"),
        ),
    )

    # Relationships (lazy="raise" to prevent accidental loading from non-owner services)
    # Note: embedding relationship is defined in Catalog/Vector services, not here
    external_ids: Mapped[list["CatalogItemExternalId"]] = relationship(
        "CatalogItemExternalId", back_populates="catalog_item", cascade="all, delete-orphan", lazy="raise"
    )

    # Helper methods to extract values from attributes JSON
    def get_power(self) -> str | None:
        """Get power from attributes."""
        return self.attributes.get("power")

    def get_toughness(self) -> str | None:
        """Get toughness from attributes."""
        return self.attributes.get("toughness")

    def get_loyalty(self) -> str | None:
        """Get loyalty from attributes."""
        return self.attributes.get("loyalty")

    def get_colors(self) -> list[str]:
        """Get colors from attributes."""
        colors = self.attributes.get("colors")
        if isinstance(colors, list):
            return colors
        return []

    def get_color_identity(self) -> list[str]:
        """Get color_identity from attributes."""
        color_identity = self.attributes.get("color_identity")
        if isinstance(color_identity, list):
            return color_identity
        return []

    def get_keywords(self) -> list[str]:
        """Get keywords from attributes."""
        keywords = self.attributes.get("keywords")
        if isinstance(keywords, list):
            return keywords
        return []

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for API responses."""
        result: dict[str, Any] = {
            "id": str(self.id),
            "game_id": str(self.game_id),
            "set_code": self.set_code,
            "set_name": self.set_name,
            "collector_number": self.collector_number,
            "name": self.canonical_name,
            "rarity": self.rarity,
            "type_line": self.type_line,
            "oracle_text": self.oracle_text,
            "mana_cost": self.mana_cost,
            "cmc": float(self.cmc) if self.cmc is not None else None,
            "power": self.get_power(),
            "toughness": self.get_toughness(),
            "loyalty": self.get_loyalty(),
            "colors": self.get_colors(),
            "color_identity": self.get_color_identity(),
            "keywords": self.get_keywords(),
            "image_uri": self.image_uri,
            "image_uri_small": self.image_uri_small,
            "released_at": self.released_at.isoformat() if self.released_at else None,
            "is_reprint": self.is_reprint,
            "is_digital": self.is_digital,
            "attributes": self.attributes,
        }
        # Include multilingual printed names only when populated
        for lang in ("es", "fr", "it", "pt", "de"):
            val = getattr(self, f"printed_name_{lang}", None)
            if val:
                result[f"printed_name_{lang}"] = val
        return result


class CatalogItemExternalId(Base):
    """External IDs for catalog items (Scryfall, TCGPlayer, etc.).

    Maps to: catalog_item_external_id
    """

    __tablename__ = "catalog_item_external_id"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    catalog_item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("catalog_item.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(50), nullable=False)  # 'scryfall', 'tcgplayer', etc.
    external_id: Mapped[str] = mapped_column(String(200), nullable=False)
    external_uri: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    # Unique constraints
    __table_args__ = (
        UniqueConstraint("catalog_item_id", "source", name="uq_catalog_item_external_id_item"),
        UniqueConstraint("source", "external_id", name="uq_catalog_item_external_id_source"),
    )

    # Relationships
    catalog_item: Mapped["CatalogItem"] = relationship("CatalogItem", back_populates="external_ids", lazy="raise")
