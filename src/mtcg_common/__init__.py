"""MTCG Common - Shared utilities for MTCG microservices."""

__version__ = "0.1.0"

from mtcg_common.config import BaseServiceSettings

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

# NOTE: BaseDatabaseManager and db_metrics are NOT imported here because they
# require SQLAlchemy, which not all services have installed (e.g. OCR service).
# Import them directly from their sub-modules where needed:
#   from mtcg_common.database import BaseDatabaseManager
#   from mtcg_common import db_metrics

__all__ = [
    "BaseServiceSettings",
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
]
