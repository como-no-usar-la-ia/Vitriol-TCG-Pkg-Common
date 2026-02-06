"""MTCG Common - Shared utilities for MTCG microservices."""

__version__ = "0.1.0"

from mtcg_common.config import BaseServiceSettings
from mtcg_common.database import BaseDatabaseManager

# Observability
from mtcg_common.logging import (
    LoggingMiddleware,
    configure_logging,
    get_logger,
)
from mtcg_common.metrics import (
    PrometheusASGIMiddleware,
    http_request_duration_seconds,
    http_requests_in_progress,
    http_requests_total,
    init_metrics,
    metrics_endpoint,
    service_info,
)

# Database metrics (TODO: implement with SQLAlchemy events)
import mtcg_common.db_metrics as db_metrics

__all__ = [
    "BaseServiceSettings",
    "BaseDatabaseManager",
    # Logging
    "configure_logging",
    "get_logger",
    "LoggingMiddleware",
    # Metrics
    "init_metrics",
    "PrometheusASGIMiddleware",
    "metrics_endpoint",
    "http_requests_total",
    "http_request_duration_seconds",
    "http_requests_in_progress",
    "service_info",
    # DB Metrics (placeholder)
    "db_metrics",
]
