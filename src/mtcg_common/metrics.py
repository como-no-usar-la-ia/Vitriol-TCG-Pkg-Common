"""Prometheus metrics module for MTCG microservices.

This module provides standardized metrics collection for all services.
Uses prometheus_client for exposition to Prometheus scraping.

Standard metrics:
- http_requests_total: Counter for total HTTP requests
- http_request_duration_seconds: Histogram for request latency
- http_requests_in_progress: Gauge for in-flight requests
- service_info: Info metric for service metadata

Raw ASGI implementation to support WebSocket connections.
"""

import re
import time
from typing import Any, Awaitable, Callable

from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    Info,
    generate_latest,
    start_http_server,
)
from starlette.responses import Response
from starlette.types import ASGIApp, Receive, Scope, Send


# Standard metrics for all MTCG services
http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)

http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0),
)

http_requests_in_progress = Gauge(
    "http_requests_in_progress",
    "HTTP requests currently in progress",
    ["method", "endpoint"],
)

service_info = Info(
    "service",
    "Service metadata",
)

# NATS Worker metrics
nats_messages_processed_total = Counter(
    "nats_messages_processed_total",
    "Total NATS messages processed",
    ["service", "consumer", "status"],  # status: success, error, retry
)

nats_message_duration_seconds = Histogram(
    "nats_message_duration_seconds",
    "NATS message processing duration",
    ["service", "consumer", "subject"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

nats_messages_in_flight = Gauge(
    "nats_messages_in_flight",
    "NATS messages currently being processed",
    ["service", "consumer"],
)

nats_consumer_lag = Gauge(
    "nats_consumer_lag",
    "NATS consumer lag (unprocessed messages)",
    ["service", "consumer", "stream"],
)

nats_dlq_messages_total = Counter(
    "nats_dlq_messages_total",
    "Total messages sent to Dead Letter Queue",
    ["service", "consumer", "original_subject"],
)

nats_outbox_events_published_total = Counter(
    "nats_outbox_events_published_total",
    "Total events published from outbox",
    ["service", "event_type", "status"],  # status: success, error
)

nats_outbox_relay_duration_seconds = Histogram(
    "nats_outbox_relay_duration_seconds",
    "Outbox relay batch processing duration",
    ["service"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)


def init_metrics(
    service_name: str,
    service_version: str = "0.1.0",
    environment: str = "development",
) -> None:
    """Initialize service info metrics.

    Args:
        service_name: Name of the service (e.g., "catalog", "library")
        service_version: Version string
        environment: Environment name (development, staging, production)
    """
    service_info.info({
        "name": service_name,
        "version": service_version,
        "environment": environment,
    })


class PrometheusASGIMiddleware:
    """ASGI middleware for Prometheus metrics collection.

    Tracks:
    - Request count by method, endpoint, and status
    - Request latency histogram
    - Requests in progress gauge

    Raw ASGI implementation to support WebSocket connections.

    Usage:
        app.add_middleware(PrometheusASGIMiddleware)
    """

    def __init__(self, app: ASGIApp, app_name: str = "app") -> None:
        """Initialize middleware.

        Args:
            app: ASGI application
            app_name: Name of the application for labeling
        """
        self.app = app
        self.app_name = app_name

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """ASGI entry point.

        Args:
            scope: ASGI scope
            receive: ASGI receive callable
            send: ASGI send callable
        """
        # Pass through WebSocket and other non-HTTP connections directly
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        # Get method and path from scope
        method = scope.get("method", "")
        path = scope.get("path", "")

        # Normalize path (replace IDs with placeholders)
        normalized_path = self._normalize_path(path)

        # Track in-progress requests
        http_requests_in_progress.labels(
            method=method,
            endpoint=normalized_path,
        ).inc()

        # Track latency
        start_time = time.perf_counter()
        status = 200  # Default status

        # Wrap send to capture status code
        async def send_wrapper(message: dict) -> None:
            """Wrapper to capture response status code."""
            nonlocal status
            if message.get("type") == "http.response.start":
                status = message.get("status", 200)
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            # Track exceptions as 500 status
            status = 500
            raise
        finally:
            # Record latency
            duration = time.perf_counter() - start_time
            http_request_duration_seconds.labels(
                method=method,
                endpoint=normalized_path,
            ).observe(duration)

            # Record request count
            http_requests_total.labels(
                method=method,
                endpoint=normalized_path,
                status=str(status),
            ).inc()

            # Decrement in-progress
            http_requests_in_progress.labels(
                method=method,
                endpoint=normalized_path,
            ).dec()

    def _normalize_path(self, path: str) -> str:
        """Normalize path by replacing dynamic segments.

        Converts paths like:
            /api/v1/cards/abc123-def456
        To:
            /api/v1/cards/:id

        Args:
            path: Raw request path

        Returns:
            Normalized path for metric labeling
        """
        # Common UUID/ID patterns to replace
        import re

        # UUID pattern
        path = re.sub(
            r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',
            ':id',
            path,
            flags=re.IGNORECASE,
        )

        # Numeric ID patterns (common in our APIs)
        path = re.sub(r'/\d+(?=/|$)', '/:id', path)

        # Specific API patterns for MTCG
        path = re.sub(r'/cards/[^/]+', '/cards/:id', path)
        path = re.sub(r'/users/[^/]+', '/users/:id', path)
        path = re.sub(r'/collections/[^/]+', '/collections/:id', path)
        path = re.sub(r'/locations/[^/]+', '/locations/:id', path)
        path = re.sub(r'/decks/[^/]+', '/decks/:id', path)

        return path


async def metrics_endpoint() -> Response:
    """Endpoint handler for Prometheus metrics.

    Returns metrics in Prometheus text format.

    Usage in FastAPI:
        @app.get("/metrics")
        async def metrics():
            from mtcg_common.metrics import metrics_endpoint
            return await metrics_endpoint()
    """
    from fastapi.responses import Response

    metrics_data = generate_latest()
    return Response(content=metrics_data, media_type="text/plain")


def start_metrics_server(port: int = 9091) -> None:
    """Start standalone Prometheus metrics HTTP server.

    Use this if you want metrics on a separate port from your main API.

    Args:
        port: Port to listen on (default: 9091)

    Note:
        This is typically NOT needed for FastAPI apps - use the
        metrics_endpoint() function instead to expose /metrics on
        the main app port.
    """
    start_http_server(port)


# Convenience exports
__all__ = [
    # HTTP metrics
    "http_requests_total",
    "http_request_duration_seconds",
    "http_requests_in_progress",
    "service_info",
    "init_metrics",
    "PrometheusASGIMiddleware",
    "metrics_endpoint",
    "start_metrics_server",
    # NATS worker metrics
    "nats_messages_processed_total",
    "nats_message_duration_seconds",
    "nats_messages_in_flight",
    "nats_consumer_lag",
    "nats_dlq_messages_total",
    "nats_outbox_events_published_total",
    "nats_outbox_relay_duration_seconds",
    # Helper classes
    "NATSMessageTracker",
    "OutboxRelayTracker",
]


class NATSMessageTracker:
    """Context manager for tracking NATS message processing.

    Automatically records processing time and status.

    Usage:
        with NATSMessageTracker("catalog", "catalog-consumer", "evt.ingest.accepted.v1") as tracker:
            # Process message...
            tracker.success()  # or tracker.error() on failure
    """

    def __init__(self, service: str, consumer: str, subject: str) -> None:
        """Initialize tracker.

        Args:
            service: Service name (e.g., "catalog", "library")
            consumer: Consumer name (e.g., "catalog-consumer", "outbox-relay")
            subject: NATS subject of the message
        """
        self.service = service
        self.consumer = consumer
        self.subject = subject
        self._status = "success"
        self._start_time: float | None = None

    def success(self) -> None:
        """Mark message as successfully processed."""
        self._status = "success"

    def error(self) -> None:
        """Mark message processing as failed."""
        self._status = "error"

    def retry(self) -> None:
        """Mark message for retry."""
        self._status = "retry"

    def __enter__(self) -> "NATSMessageTracker":
        """Enter context - start tracking."""
        self._start_time = time.perf_counter()
        nats_messages_in_flight.labels(
            service=self.service,
            consumer=self.consumer,
        ).inc()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit context - record metrics."""
        # Calculate duration
        duration = time.perf_counter() - self._start_time if self._start_time else 0

        # If exception occurred, mark as error
        if exc_type is not None:
            self._status = "error"

        # Record metrics
        nats_message_duration_seconds.labels(
            service=self.service,
            consumer=self.consumer,
            subject=self.subject,
        ).observe(duration)

        nats_messages_processed_total.labels(
            service=self.service,
            consumer=self.consumer,
            status=self._status,
        ).inc()

        nats_messages_in_flight.labels(
            service=self.service,
            consumer=self.consumer,
        ).dec()


class OutboxRelayTracker:
    """Context manager for tracking outbox relay batch processing.

    Usage:
        with OutboxRelayTracker("catalog") as tracker:
            # Process batch...
            tracker.record_success("evt.catalog.resolved.v1", 5)
            tracker.record_error("evt.catalog.resolved.v1", 1)
    """

    def __init__(self, service: str) -> None:
        """Initialize tracker.

        Args:
            service: Service name (e.g., "catalog", "library")
        """
        self.service = service
        self._start_time: float | None = None
        self._success_counts: dict[str, int] = {}
        self._error_counts: dict[str, int] = {}

    def record_success(self, event_type: str, count: int = 1) -> None:
        """Record successful event publication."""
        self._success_counts[event_type] = self._success_counts.get(event_type, 0) + count
        nats_outbox_events_published_total.labels(
            service=self.service,
            event_type=event_type,
            status="success",
        ).inc(count)

    def record_error(self, event_type: str, count: int = 1) -> None:
        """Record failed event publication."""
        self._error_counts[event_type] = self._error_counts.get(event_type, 0) + count
        nats_outbox_events_published_total.labels(
            service=self.service,
            event_type=event_type,
            status="error",
        ).inc(count)

    def __enter__(self) -> "OutboxRelayTracker":
        """Enter context - start tracking."""
        self._start_time = time.perf_counter()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit context - record duration."""
        duration = time.perf_counter() - self._start_time if self._start_time else 0
        nats_outbox_relay_duration_seconds.labels(
            service=self.service,
        ).observe(duration)
