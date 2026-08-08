"""
Application entry point.

Usage:
    python -m app.main
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from app.core.container import build_container
from app.ui.main_window import MainWindow
from app.ui.theme import DARK_STYLESHEET

logger = logging.getLogger(__name__)


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)
    app.setApplicationName("Lexicon AI")
    app.setOrganizationName("LexiconAI")

    container = build_container()
    logger.info("Lexicon AI starting up (data dir: %s)", container.paths.root)

    window = MainWindow(container)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
