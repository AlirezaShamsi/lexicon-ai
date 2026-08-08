"""
Right panel: statistics dashboard (Words Learned, Today's Words,
Mastered, Need Review, Learning Progress) plus quick-launch buttons
for Quiz Mode and Flashcard Mode.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from app.services.stats_service import DashboardStats


class StatTile(QFrame):
    def __init__(self, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self.value_label = QLabel("0")
        self.value_label.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(self.value_label)
        caption = QLabel(label)
        caption.setObjectName("MutedLabel")
        layout.addWidget(caption)

    def set_value(self, value: int) -> None:
        self.value_label.setText(str(value))


class RightPanel(QWidget):
    quiz_requested = Signal()
    flashcards_requested = Signal()
    review_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("RightPanel")
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        title = QLabel("Statistics")
        title.setObjectName("HeaderLabel")
        layout.addWidget(title)

        grid = QHBoxLayout()
        self.total_tile = StatTile("Words Learned")
        self.today_tile = StatTile("Today's Words")
        grid.addWidget(self.total_tile)
        grid.addWidget(self.today_tile)
        layout.addLayout(grid)

        grid2 = QHBoxLayout()
        self.mastered_tile = StatTile("Mastered")
        self.review_tile = StatTile("Need Review")
        grid2.addWidget(self.mastered_tile)
        grid2.addWidget(self.review_tile)
        layout.addLayout(grid2)

        progress_label = QLabel("LEARNING PROGRESS")
        progress_label.setObjectName("SectionLabel")
        layout.addWidget(progress_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        layout.addWidget(self.progress_bar)

        self.progress_caption = QLabel("")
        self.progress_caption.setObjectName("MutedLabel")
        layout.addWidget(self.progress_caption)

        layout.addSpacing(12)
        actions_label = QLabel("PRACTICE")
        actions_label.setObjectName("SectionLabel")
        layout.addWidget(actions_label)

        review_button = QPushButton("⏰  Start Review Queue")
        review_button.clicked.connect(self.review_requested.emit)
        layout.addWidget(review_button)

        quiz_button = QPushButton("📝  Quiz Mode")
        quiz_button.clicked.connect(self.quiz_requested.emit)
        layout.addWidget(quiz_button)

        flashcard_button = QPushButton("🗂  Flashcard Mode")
        flashcard_button.clicked.connect(self.flashcards_requested.emit)
        layout.addWidget(flashcard_button)

        layout.addStretch(1)

    def update_stats(self, stats: DashboardStats) -> None:
        self.total_tile.set_value(stats.total_words)
        self.today_tile.set_value(stats.words_added_today)
        self.mastered_tile.set_value(stats.mastered)
        self.review_tile.set_value(stats.need_review)

        total_tracked = stats.mastered + stats.learning + stats.new + stats.need_review
        percent = int((stats.mastered / total_tracked) * 100) if total_tracked else 0
        self.progress_bar.setValue(percent)
        self.progress_caption.setText(f"{stats.mastered} of {total_tracked} words mastered")
