"""About dialog — app identity, version, and author/credit information."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import AppMeta


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {AppMeta.NAME}")
        self.setFixedWidth(380)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel(AppMeta.NAME)
        title.setObjectName("WordTitle")
        layout.addWidget(title)

        tagline = QLabel("A desktop app for learning English vocabulary, automatically.")
        tagline.setObjectName("MutedLabel")
        tagline.setWordWrap(True)
        layout.addWidget(tagline)

        version = QLabel(f"Version {AppMeta.VERSION}")
        version.setObjectName("MutedLabel")
        layout.addWidget(version)

        layout.addSpacing(8)

        author_label = QLabel("Created by")
        author_label.setObjectName("SectionLabel")
        layout.addWidget(author_label)

        author_row = QHBoxLayout()
        author_name = QLabel(f"<b>{AppMeta.AUTHOR}</b>")
        author_row.addWidget(author_name)
        author_row.addStretch(1)
        layout.addLayout(author_row)

        github_button = QPushButton(f"🔗  {AppMeta.AUTHOR_GITHUB_URL.replace('https://', '')}")
        github_button.setCursor(Qt.CursorShape.PointingHandCursor)
        github_button.clicked.connect(
            lambda: QDesktopServices.openUrl(AppMeta.AUTHOR_GITHUB_URL)
        )
        layout.addWidget(github_button)

        repo_button = QPushButton(f"📦  Project repository")
        repo_button.setCursor(Qt.CursorShape.PointingHandCursor)
        repo_button.clicked.connect(lambda: QDesktopServices.openUrl(AppMeta.REPO_URL))
        layout.addWidget(repo_button)

        layout.addSpacing(8)

        close_button = QPushButton("Close")
        close_button.setObjectName("PrimaryButton")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button)
