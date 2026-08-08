"""
Centralized logging configuration.

Every module should obtain its logger via `logging.getLogger(__name__)`
after `configure_logging()` has run once at application startup. Logs are
written both to the console (for development) and to a rotating file
under the app's data directory (for diagnosing issues in the field).
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from app.core.paths import AppPaths

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_configured = False


def configure_logging(paths: AppPaths, level: str = "INFO") -> None:
    """Configure the root logger with console + rotating file handlers.

    Idempotent: calling this more than once (e.g. in tests) will not
    duplicate handlers.
    """
    global _configured
    if _configured:
        return

    paths.ensure_directories()
    log_file = paths.logs_dir / "lexicon.log"

    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    # Third-party libraries are noisy at INFO/DEBUG; keep them quieter.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    _configured = True
