"""Logging estructurado con structlog + redacción de PII.

Cumple RNF-10 (trazabilidad) + RNF-07 (Ley 1581 Habeas Data).
Ver docs/glossary.md para definición de PII.
"""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import MutableMapping
from typing import Any, cast

import structlog

# Patrones de PII a redactar. Ampliar si aparecen nuevos casos.
CEDULA_RE = re.compile(r"\b\d{6,12}\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def redact_pii(_: Any, __: str, event_dict: MutableMapping[str, Any]) -> MutableMapping[str, Any]:
    """Structlog processor: enmascara PII en valores tipo str del event dict."""
    for key, value in list(event_dict.items()):
        if isinstance(value, str):
            redactado = CEDULA_RE.sub("[REDACTED:CEDULA]", value)
            redactado = EMAIL_RE.sub("[REDACTED:EMAIL]", redactado)
            event_dict[key] = redactado
    return event_dict


def configure_logging(level: str = "INFO") -> None:
    """Configura structlog para stdout con formato legible.

    En producción cambiar a JSONRenderer para integración con log aggregators.
    """
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            redact_pii,
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """Fábrica de loggers. Uso: `log = get_logger(__name__)`."""
    return cast(structlog.BoundLogger, structlog.get_logger(name))
