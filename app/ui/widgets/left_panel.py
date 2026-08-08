"""
Home page's left column: add-word box, search, and the word list.

Deliberately minimal — library navigation (Favorites/Review Queue),
statistics, and practice actions live on the separate Dashboard page
(see `app/ui/widgets/dashboard_page.py`) so the home screen stays
focused on the two things a person opens the app to do: add a word, or
find one they already added.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.database.models.word import Word


class LeftPanel(QWidget):
    """Emits signals; owns no business logic (that lives in MainWindow/services)."""

    add_word_requested = Signal(str)
    search_changed = Signal(str)
    word_selected = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("LeftPanel")
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self.add_input = QLineEdit()
        self.add_input.setPlaceholderText("Type a word and press Enter…")
        self.add_input.returnPressed.connect(self._emit_add_word)
        layout.addWidget(self.add_input)

        self.add_button = QPushButton("＋  Add Word")
        self.add_button.setObjectName("PrimaryButton")
        self.add_button.clicked.connect(self._emit_add_word)
        layout.addWidget(self.add_button)

        layout.addSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍  Search your vocabulary…")
        self.search_input.textChanged.connect(self.search_changed.emit)
        layout.addWidget(self.search_input)

        self.words_label = QLabel("WORDS YOU'VE LEARNED")
        self.words_label.setObjectName("SectionLabel")
        layout.addWidget(self.words_label)

        self.word_list = QListWidget()
        self.word_list.currentItemChanged.connect(self._emit_word_selected)
        layout.addWidget(self.word_list, stretch=1)

    def _emit_add_word(self) -> None:
        word = self.add_input.text().strip()
        if word:
            self.add_word_requested.emit(word)
            self.add_input.clear()

    def _emit_word_selected(self, current: QListWidgetItem, _previous) -> None:
        if current:
            self.word_selected.emit(current.data(1000))

    def set_words(self, words: list[Word], *, label: str | None = None) -> None:
        self.words_label.setText(label or "WORDS YOU'VE LEARNED")
        self.word_list.blockSignals(True)
        self.word_list.clear()
        for word in words:
            star = "★ " if word.is_favorite else ""
            item = QListWidgetItem(f"{star}{word.display_form}")
            item.setData(1000, word.id)
            self.word_list.addItem(item)
        self.word_list.blockSignals(False)

    def select_word(self, word_id: int) -> None:
        for i in range(self.word_list.count()):
            item = self.word_list.item(i)
            if item.data(1000) == word_id:
                self.word_list.setCurrentItem(item)
                return

    def set_loading(self, loading: bool) -> None:
        self.add_input.setEnabled(not loading)
        self.add_button.setEnabled(not loading)
        self.add_button.setText("Adding…" if loading else "＋  Add Word")
