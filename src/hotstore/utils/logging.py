"""Logging helpers using structlog with fallback to stdlib logging."""

from __future__ import annotations

import logging
from pathlib import Path

try:  # pragma: no cover - optional dependency
    import structlog
except Exception:  # pragma: no cover
    structlog = None


def configure_logging(log_path: Path | None = None) -> None:
    """Configure structlog for console and optional file logging."""

    if structlog is not None:
        processors: list = [
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]

        structlog.configure(
            processors=processors,
            wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
            logger_factory=structlog.PrintLoggerFactory(),
        )
    else:  # pragma: no cover - fallback
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_path, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter("%(message)s"))
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.INFO)
        root_logger.addHandler(file_handler)


def get_logger():
    if structlog is not None:
        return structlog.get_logger()
    return logging.getLogger("hotstore")


__all__ = ["configure_logging", "get_logger"]
