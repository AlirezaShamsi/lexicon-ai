"""
Dashboard page: everything that isn't "add a word" or "find a word" —
statistics, practice launch points, and library navigation (Favorites,
Review Queue, Recently Added). Reached via the top nav bar, kept
separate from the home page per the "home screen should only have
add/search/word-list" requirement.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from app.ui.widgets.right_panel import RightPanel


class LibraryNav(QFrame):
    """The library filters that used to live on the home screen's left panel."""

    filter_selected = Signal(str)  # "all" | "favorites" | "due" | "recent"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(6)

        title = QLabel("Library")
        title.setObjectName("HeaderLabel")
        layout.addWidget(title)

        self.filter_list = QListWidget()
        for key, label in [
            ("all", "📚  All Words"),
            ("favorites", "★  Favorites"),
            ("due", "⏰  Review Queue"),
            ("recent", "🆕  Recently Added"),
        ]:
            item = QListWidgetItem(label)
            item.setData(1000, key)
            self.filter_list.addItem(item)
        self.filter_list.itemClicked.connect(lambda item: self.filter_selected.emit(item.data(1000)))
        layout.addWidget(self.filter_list, stretch=1)


class DashboardPage(QWidget):
    """Combines the library navigation and the statistics/practice panel."""

    filter_selected = Signal(str)
    quiz_requested = Signal()
    flashcards_requested = Signal()
    review_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        self.library_nav = LibraryNav()
        self.library_nav.filter_selected.connect(self.filter_selected.emit)
        layout.addWidget(self.library_nav, stretch=1)

        self.right_panel = RightPanel()
        self.right_panel.quiz_requested.connect(self.quiz_requested.emit)
        self.right_panel.flashcards_requested.connect(self.flashcards_requested.emit)
        self.right_panel.review_requested.connect(self.review_requested.emit)
        layout.addWidget(self.right_panel, stretch=2)

    def update_stats(self, stats) -> None:
        self.right_panel.update_stats(stats)
