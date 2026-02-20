"""Shared SQLAlchemy models for MTCG microservices.

These models are used across multiple services and should be imported
from this module rather than duplicated in each service.

Models included:
- OutboxEvent: Outbox pattern for reliable event publishing
- ProcessedEvent: Track processed events for idempotency
- OutboxPoison: Poison queue for failed events
"""

import datetime
import uuid

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all shared models."""
    pass


class OutboxEvent(Base):
    """Outbox pattern for reliable event publishing (UNIFIED).

    Stores events to be published to NATS. Events are written to the database
    in the same transaction as business data, then a separate process publishes
    them to NATS and marks them as published.

    Usage:
        Each service should set the default service_name when creating instances:
        event = OutboxEvent(service_name="catalog", ...)
    """

    __tablename__ = "outbox_event_unified"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    service_name: Mapped[str] = mapped_column(String(50), nullable=False)

    # Event envelope (required fields)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False)
    event_type: Mapped[str] = mapped_column(String(255), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    occurred_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    producer: Mapped[str] = mapped_column(String(255), nullable=False)

    # Partitioning and routing
    topic: Mapped[str] = mapped_column(String(255), nullable=False)
    partition_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(100), nullable=False)
    user_id: Mapped[str] = mapped_column(String(200), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Event payload
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)

    # Publishing status
    published: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    published_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_attempt_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Unique constraint
    __table_args__ = (
        UniqueConstraint("service_name", "event_id", name="uq_outbox_event_unified"),
    )

    def __repr__(self) -> str:
        return (
            f"<OutboxEvent(id={self.id}, service_name={self.service_name}, "
            f"event_type={self.event_type}, published={self.published})>"
        )


class ProcessedEvent(Base):
    """Track processed events for idempotency (UNIFIED).

    When a service processes an event, it records the event_id here.
    This allows the service to detect and skip duplicate events.

    Usage:
        Each service should set service_name and consumer_name appropriately:
        processed = ProcessedEvent(
            service_name="library",
            consumer_name="library-consumer",
            event_id="evt-123",
        )
    """

    __tablename__ = "processed_event_unified"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    service_name: Mapped[str] = mapped_column(String(50), nullable=False)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False)
    consumer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    processed_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Unique constraint
    __table_args__ = (
        UniqueConstraint(
            "service_name", "event_id", "consumer_name", name="uq_processed_event_unified"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<ProcessedEvent(service_name={self.service_name}, "
            f"event_id={self.event_id}, consumer_name={self.consumer_name})>"
        )


class OutboxPoison(Base):
    """Poison queue for failed outbox events (UNIFIED).

    Events that fail after max retries are moved here for manual inspection
    or automated cleanup. This prevents the outbox table from filling up
    with permanently failed events.

    Usage:
        When an event exceeds retry_count threshold, move it to this table:
        poison = OutboxPoison(
            service_name=event.service_name,
            event_id=event.event_id,
            # ... copy other fields ...
            moved_to_poison_at=datetime.now(timezone.utc),
        )
    """

    __tablename__ = "outbox_poison_unified"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    service_name: Mapped[str] = mapped_column(String(50), nullable=False)

    # Reference to original outbox event
    original_id: Mapped[uuid.UUID] = mapped_column(nullable=False)

    # Event envelope
    event_id: Mapped[str] = mapped_column(String(100), nullable=False)
    event_type: Mapped[str] = mapped_column(String(255), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    occurred_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    producer: Mapped[str] = mapped_column(String(255), nullable=False)

    # Partitioning and routing
    topic: Mapped[str] = mapped_column(String(255), nullable=False)
    partition_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(100), nullable=False)
    user_id: Mapped[str] = mapped_column(String(200), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Event payload
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)

    # Failure info
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_attempt_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    moved_to_poison_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:
        return (
            f"<OutboxPoison(id={self.id}, service_name={self.service_name}, "
            f"event_type={self.event_type})>"
        )
