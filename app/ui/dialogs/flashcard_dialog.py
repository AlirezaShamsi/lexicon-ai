"""
Flashcard Mode dialog.

Card front: Word + image. Card back: Meaning, IPA, Example, Translation,
Synonyms. Grading a card (Again/Hard/Good/Easy) drives the SM-2
scheduler via `SrsService`.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import ReviewGrade
from app.database.models.word import Word
from app.services.srs.srs_service import SrsService


class FlashcardDialog(QDialog):
    def __init__(self, words: list[Word], srs_service: SrsService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Flashcard Mode")
        self.resize(420, 460)
        self._words = words
        self._srs = srs_service
        self._index = 0
        self._showing_back = False
        self._build_ui()
        self._render_card()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        self.progress_label = QLabel()
        self.progress_label.setObjectName("MutedLabel")
        layout.addWidget(self.progress_label)

        self.card = QFrame()
        self.card.setObjectName("Card")
        self.card.setMinimumHeight(260)
        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(20, 20, 20, 20)
        self.card_layout.setSpacing(8)
        layout.addWidget(self.card, stretch=1)

        self.flip_button = QPushButton("Flip Card")
        self.flip_button.setObjectName("PrimaryButton")
        self.flip_button.clicked.connect(self._flip)
        layout.addWidget(self.flip_button)

        self.grade_row = QHBoxLayout()
        self._grade_buttons: dict[ReviewGrade, QPushButton] = {}
        for grade, label in [
            (ReviewGrade.AGAIN, "Again"),
            (ReviewGrade.HARD, "Hard"),
            (ReviewGrade.GOOD, "Good"),
            (ReviewGrade.EASY, "Easy"),
        ]:
            button = QPushButton(label)
            button.setEnabled(False)
            button.clicked.connect(lambda _, g=grade: self._grade_card(g))
            self.grade_row.addWidget(button)
            self._grade_buttons[grade] = button
        layout.addLayout(self.grade_row)

    def _clear_card(self) -> None:
        while self.card_layout.count():
            item = self.card_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _render_card(self) -> None:
        self._clear_card()
        self._showing_back = False
        for button in self._grade_buttons.values():
            button.setEnabled(False)

        if self._index >= len(self._words):
            self.progress_label.setText("")
            done = QLabel("🎉 You've reviewed every card in this deck.")
            done.setObjectName("HeaderLabel")
            self.card_layout.addWidget(done)
            self.flip_button.setEnabled(False)
            return

        word = self._words[self._index]
        self.progress_label.setText(f"Card {self._index + 1} of {len(self._words)}")

        title = QLabel(word.display_form)
        title.setObjectName("WordTitle")
        self.card_layout.addWidget(title)

        if word.image_path:
            image_label = QLabel()
            pixmap = QPixmap(word.image_path)
            if not pixmap.isNull():
                image_label.setPixmap(pixmap.scaledToWidth(220, Qt.TransformationMode.SmoothTransformation))
            self.card_layout.addWidget(image_label)

        self.card_layout.addStretch(1)
        self.flip_button.setEnabled(True)
        self.flip_button.setText("Flip Card")

    def _flip(self) -> None:
        if self._index >= len(self._words):
            return
        word = self._words[self._index]
        self._clear_card()
        self._showing_back = True

        if word.ipa:
            ipa = QLabel(word.ipa)
            ipa.setObjectName("IpaLabel")
            self.card_layout.addWidget(ipa)

        for sense in word.senses[:2]:
            definition = QLabel(f"• {sense.definition_en}")
            definition.setWordWrap(True)
            self.card_layout.addWidget(definition)
            if sense.meaning_fa:
                meaning = QLabel(sense.meaning_fa)
                meaning.setObjectName("MutedLabel")
                meaning.setWordWrap(True)
                self.card_layout.addWidget(meaning)
            if sense.example_en:
                example = QLabel(f"“{sense.example_en}”")
                example.setStyleSheet("font-style: italic;")
                example.setWordWrap(True)
                self.card_layout.addWidget(example)
            if sense.synonyms:
                syn = QLabel("Synonyms: " + ", ".join(sense.synonyms))
                syn.setObjectName("MutedLabel")
                syn.setWordWrap(True)
                self.card_layout.addWidget(syn)

        self.card_layout.addStretch(1)
        self.flip_button.setEnabled(False)
        for button in self._grade_buttons.values():
            button.setEnabled(True)

    def _grade_card(self, grade) -> None:
        word = self._words[self._index]
        self._srs.submit_review(word.id, grade)
        self._index += 1
        self._render_card()
