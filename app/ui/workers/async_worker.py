"""
Bridges Python `asyncio` coroutines (used by the provider/translation/
media services) into Qt's signal/slot world, off the UI thread.

Why this exists
----------------
PySide6's event loop and `asyncio`'s event loop are not the same thing.
Rather than pull in a third-party Qt/asyncio integration, each async
call is run to completion inside a dedicated `QThread` via
`asyncio.run()`. This keeps the dependency surface small and keeps every
network call off the UI thread, which is the actual requirement (a
responsive UI while "meticulous" is being fetched from three APIs).
"""

from __future__ import annotations

import logging
import traceback
from typing import Any, Awaitable, Callable

from PySide6.QtCore import QObject, QThread, Signal

logger = logging.getLogger(__name__)


class AsyncWorker(QThread):
    """Runs a single coroutine-producing callable on a background thread."""

    succeeded = Signal(object)
    failed = Signal(str)
    finished_work = Signal()

    def __init__(
        self, coro_factory: Callable[[], Awaitable[Any]], parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._coro_factory = coro_factory

    def run(self) -> None:
        import asyncio

        try:
            result = asyncio.run(self._coro_factory())
            self.succeeded.emit(result)
        except Exception as exc:  # noqa: BLE001 - surface every failure to the UI
            logger.error("Async worker failed: %s\n%s", exc, traceback.format_exc())
            self.failed.emit(str(exc))
        finally:
            self.finished_work.emit()
