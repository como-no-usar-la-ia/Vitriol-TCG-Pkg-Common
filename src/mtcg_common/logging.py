"""Structured logging configuration for MTCG microservices.

This module provides standardized JSON logging using structlog.
All services should use this for consistent log formatting.

Log structure:
{
    "timestamp": "2026-02-06T10:30:00.123Z",
    "level": "info",
    "service": "library-service",
    "environment": "development",
    "tenant_id": "tenant_123",
    "user_id": "user_456",
    "request_id": "abc-123-def",
    "correlation_id": "correlation-xyz",
    "message": "Processing card addition",
    "context": {...},
    "error": "Error message (if exception)",
    "exception": "Full traceback (if exception)"
}
"""

import logging
import sys
from typing import Any

import structlog
from structlog.types import EventDict, Processor


def add_service_info(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add service information to log entries.

    Args:
        logger: Logger instance
        method_name: Log method (info, error, etc.)
        event_dict: Event dictionary to modify

    Returns:
        Modified event dictionary with service info
    """
    # Service name should be set during configuration
    service_name = event_dict.get("_service_name", "mtcg-service")
    event_dict["service"] = service_name
    return event_dict


def add_environment(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Add environment to log entries.

    Args:
        logger: Logger instance
        method_name: Log method
        event_dict: Event dictionary to modify

    Returns:
        Modified event dictionary with environment
    """
    environment = event_dict.get("_environment", "development")
    event_dict["environment"] = environment
    return event_dict


def rename_message(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Rename 'event' key to 'message' for consistency.

    Args:
        logger: Logger instance
        method_name: Log method
        event_dict: Event dictionary to modify

    Returns:
        Modified event dictionary
    """
    event_dict["message"] = event_dict.pop("event")
    return event_dict


def drop_color_message_key(logger: Any, method_name: str, event_dict: EventDict) -> EventDict:
    """Drop color key from structlog stdlib output.

    Args:
        logger: Logger instance
        method_name: Log method
        event_dict: Event dictionary to modify

    Returns:
        Modified event dictionary
    """
    event_dict.pop("color_message", None)
    return event_dict


def configure_logging(
    service_name: str,
    environment: str = "development",
    log_level: str = "INFO",
    json_format: bool = True,
) -> None:
    """Configure structured logging for the service.

    Args:
        service_name: Name of the service (e.g., "catalog-service")
        environment: Environment name (development, staging, production)
        log_level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        json_format: Whether to use JSON format (True) or human-readable (False)

    Example:
        from mtcg_common.logging import configure_logging, get_logger

        configure_logging(
            service_name="catalog-service",
            environment="development",
            log_level="INFO",
        )

        logger = get_logger(__name__)
        logger.info("Service started", port=8001)
    """
    # Convert string log level to int
    level = getattr(logging, log_level.upper(), logging.INFO)

    # Shared processors
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        # Custom processors
        add_service_info,
        add_environment,
    ]

    if json_format:
        # Production/development JSON format
        renderer = structlog.processors.JSONRenderer()
    else:
        # Development console format
        renderer = structlog.dev.ConsoleRenderer(
            colors=True,
            exception_formatter=structlog.dev.plain_traceback,
        )
        shared_processors.extend([
            rename_message,
            drop_color_message_key,
        ])

    # Configure structlog
    structlog.configure(
        processors=shared_processors + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Configure stdlib logging for Structlog integration
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )

    # Set up processor formatter
    formatter = structlog.stdlib.ProcessorFormatter(
        processor=renderer,
    )

    # Configure all loggers to use this formatter
    for handler in logging.root.handlers:
        handler.setFormatter(formatter)

    # Set service and environment in context
    structlog.contextvars.bind_contextvars(
        _service_name=service_name,
        _environment=environment,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Get a structured logger instance.

    Args:
        name: Logger name (typically __name__ of the module)

    Returns:
        Structured logger instance

    Example:
        from mtcg_common.logging import get_logger

        logger = get_logger(__name__)
        logger.info("Processing request", user_id="123")
    """
    return structlog.get_logger(name)


class LoggingMiddleware:
    """Middleware to add request context to logs.

    Injects request_id, correlation_id, tenant_id, and user_id
    into the logging context for each request.

    Usage with FastAPI:
        from mtcg_common.logging import LoggingMiddleware

        app.add_middleware(LoggingMiddleware)
    """

    def __init__(self, app) -> None:
        """Initialize middleware.

        Args:
            app: ASGI application
        """
        from fastapi import FastAPI

        self.app = app
        self.is_fastapi = isinstance(app, FastAPI)

    async def __call__(self, scope, receive, send) -> None:
        """Process request and add logging context."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Import here to avoid hard dependency on FastAPI
        from fastapi import Request, Response
        from starlette.middleware.base import BaseHTTPMiddleware
        from starlette.types import ASGIApp

        # Create request context
        import uuid

        request_id = str(uuid.uuid4())

        # Extract headers for context
        headers = dict(scope.get("headers", []))
        correlation_id = headers.get(b"x-correlation-id", b"").decode()
        if not correlation_id:
            correlation_id = request_id

        tenant_id = headers.get(b"x-tenant-id", b"").decode()
        user_id = headers.get(b"x-user-id", b"").decode()

        # Bind context for this request
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            correlation_id=correlation_id,
        )

        if tenant_id:
            structlog.contextvars.bind_contextvars(tenant_id=tenant_id)
        if user_id:
            structlog.contextvars.bind_contextvars(user_id=user_id)

        # Log request start
        logger = get_logger("mtcg.request")
        logger.info(
            "Request started",
            method=scope["method"],
            path=scope["path"],
        )

        try:
            await self.app(scope, receive, send)
        except Exception as e:
            logger.error(
                "Request failed",
                error=str(e),
                exc_info=True,
            )
            raise
        finally:
            # Clean up context
            structlog.contextvars.unbind_contextvars(
                "request_id",
                "correlation_id",
                "tenant_id",
                "user_id",
            )


__all__ = [
    "configure_logging",
    "get_logger",
    "LoggingMiddleware",
]
