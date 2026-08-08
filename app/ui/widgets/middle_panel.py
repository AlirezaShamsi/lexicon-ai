"""
Middle panel: full detail view of the selected word — IPA, meaning,
example, translation, synonyms/antonyms, image, and audio buttons.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.database.models.word import Word

_CHIPS_PER_ROW = 4


def _wrapped_label(text: str, *, rtl: bool = False, muted: bool = False, italic: bool = False) -> QLabel:
    """A QLabel configured once, consistently, for word-wrapping long text.

    Explicit `sizePolicy` + `alignment` (rather than relying on defaults)
    is what prevents the text-clipping/overlap artifacts that showed up
    when a card's height didn't recompute correctly for wrapped Persian
    text nested several layouts deep.
    """
    label = QLabel(text)
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if rtl:
        label.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
    else:
        label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    if muted:
        label.setObjectName("MutedLabel")
    if italic:
        current = label.styleSheet()
        label.setStyleSheet(current + "font-style: italic;")
    return label


def _chip_flow(items: list[str], *, on_click=None) -> QWidget:
    """Wrap a list of short strings into rows of buttons/chips that never
    overflow the container width, instead of one long horizontal row."""
    wrapper = QWidget()
    outer = QVBoxLayout(wrapper)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(6)

    for start in range(0, len(items), _CHIPS_PER_ROW):
        row_widget = QWidget()
        row = QHBoxLayout(row_widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        for item in items[start:start + _CHIPS_PER_ROW]:
            if on_click:
                button = QPushButton(item)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(lambda _, w=item: on_click(w))
                row.addWidget(button)
            else:
                chip = QLabel(item)
                chip.setObjectName("MutedLabel")
                chip.setStyleSheet(
                    "background-color: #2e3346; border-radius: 8px; padding: 4px 10px;"
                )
                row.addWidget(chip)
        row.addStretch(1)
        outer.addWidget(row_widget)
    return wrapper


class PersianMeaningBanner(QFrame):
    """Prominent, always-visible Persian meaning banner (spec item #1: the
    Persian meaning must never be buried — it's the first thing shown
    after the header, above the per-sense detail cards)."""

    def __init__(self, word: Word, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        label = QLabel("PERSIAN MEANING")
        label.setObjectName("SectionLabel")
        layout.addWidget(label)

        text = word.persian_meaning_combined or "در دسترس نیست (Unavailable)"
        meaning = _wrapped_label(text, rtl=True)
        meaning.setStyleSheet("font-size: 17px; font-weight: 600; color: #ffffff;")
        layout.addWidget(meaning)

        if word.persian_explanation:
            layout.addSpacing(2)
            explanation = _wrapped_label(word.persian_explanation, rtl=True, muted=True)
            layout.addWidget(explanation)


class EtymologySection(QFrame):
    """ETYMOLOGY section — origin/prefix/root/suffix when literally sourced,
    otherwise the explicit "Etymology unavailable" per the no-fabrication
    requirement."""

    def __init__(self, word: Word, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        label = QLabel("ETYMOLOGY")
        label.setObjectName("SectionLabel")
        layout.addWidget(label)

        if not word.etymology_available:
            unavailable = QLabel("Etymology unavailable")
            unavailable.setObjectName("MutedLabel")
            layout.addWidget(unavailable)
            return

        if word.etymology_origin:
            layout.addWidget(self._field_row("Origin", word.etymology_origin))
        if word.etymology_prefix:
            layout.addWidget(self._field_row("Prefix", word.etymology_prefix))
        if word.etymology_root:
            layout.addWidget(self._field_row("Root", word.etymology_root))
        if word.etymology_suffix:
            layout.addWidget(self._field_row("Suffix", word.etymology_suffix))
        if word.etymology_root_meaning:
            layout.addWidget(self._field_row("Root meaning", word.etymology_root_meaning))
        if word.etymology_notes:
            layout.addWidget(_wrapped_label(word.etymology_notes))
        if word.etymology_source:
            source = QLabel(f"Source: {word.etymology_source}")
            source.setObjectName("MutedLabel")
            layout.addWidget(source)

    def _field_row(self, label: str, value: str) -> QWidget:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        tag = QLabel(f"{label}:")
        tag.setObjectName("MutedLabel")
        tag.setMinimumWidth(90)
        tag.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        h.addWidget(tag)
        h.addWidget(_wrapped_label(value), stretch=1)
        return row


class WordFamilySection(QFrame):
    """WORD FAMILY section — real related forms, clickable to open/add them."""

    related_word_clicked = Signal(str)

    def __init__(self, word: Word, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        label = QLabel("WORD FAMILY")
        label.setObjectName("SectionLabel")
        layout.addWidget(label)

        family = [w for w in word.word_family if w != word.headword]
        if not family:
            unavailable = QLabel("Word family unavailable")
            unavailable.setObjectName("MutedLabel")
            layout.addWidget(unavailable)
            return

        layout.addWidget(_chip_flow(family[:12], on_click=self.related_word_clicked.emit))


class SenseTab(QWidget):
    """One meaning/definition's content — used as a single QTabWidget page."""

    def __init__(self, sense, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        pos_label = QLabel(sense.part_of_speech.value.upper())
        pos_label.setObjectName("SectionLabel")
        layout.addWidget(pos_label)

        layout.addWidget(_wrapped_label(sense.definition_en))

        if sense.meaning_fa:
            layout.addWidget(_wrapped_label(sense.meaning_fa, rtl=True, muted=True))

        if sense.example_en:
            layout.addWidget(_wrapped_label(f"“{sense.example_en}”", italic=True))

        if sense.example_fa:
            layout.addWidget(_wrapped_label(sense.example_fa, rtl=True, muted=True))

        if sense.synonyms:
            layout.addWidget(self._chip_row("Synonyms", sense.synonyms))
        if sense.antonyms:
            layout.addWidget(self._chip_row("Antonyms", sense.antonyms))

        layout.addStretch(1)

    def _chip_row(self, label: str, items: list[str]) -> QWidget:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 4, 0, 0)
        h.setSpacing(8)
        tag = QLabel(f"{label}:")
        tag.setObjectName("MutedLabel")
        tag.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        h.addWidget(tag)
        h.addWidget(_wrapped_label(", ".join(items)), stretch=1)
        return row


class SensesWidget(QFrame):
    """Every sense of the word, one-at-a-time via tabs.

    Stacking every definition/example/synonym-list vertically for a
    common word with 10+ senses (e.g. "water") produced one enormous
    scrolling section that buried everything below it. Tabs keep each
    sense's content self-contained and the overall detail view a
    predictable height regardless of how many meanings a word has.
    """

    def __init__(self, senses: list, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(0)

        if len(senses) <= 1:
            # A single sense doesn't need tab chrome at all.
            content = SenseTab(senses[0]) if senses else QWidget()
            layout.addWidget(content)
            return

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        for index, sense in enumerate(senses, start=1):
            short_label = f"{index}. {sense.part_of_speech.value[:4].capitalize()}"
            tabs.addTab(SenseTab(sense), short_label)
        layout.addWidget(tabs)


class MiddlePanel(QWidget):
    play_uk_requested = Signal(int)
    play_us_requested = Signal(int)
    favorite_toggled = Signal(int)
    delete_requested = Signal(int)
    related_word_clicked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("MiddlePanel")
        self._word_id: int | None = None
        self._build_ui()
        self.show_empty_state()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(self.scroll)

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setSpacing(14)
        self.scroll.setWidget(self.content)

    def show_empty_state(self) -> None:
        self._clear()
        placeholder = QLabel("Add or select a word to see its full details here.")
        placeholder.setObjectName("MutedLabel")
        placeholder.setWordWrap(True)
        self.content_layout.addWidget(placeholder)
        self.content_layout.addStretch(1)

    def _clear(self) -> None:
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def display_word(self, word: Word) -> None:
        self._word_id = word.id
        self._clear()

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel(word.display_form)
        title.setObjectName("WordTitle")
        title_col.addWidget(title)
        if word.ipa:
            ipa = QLabel(word.ipa)
            ipa.setObjectName("IpaLabel")
            title_col.addWidget(ipa)
        header.addLayout(title_col)
        header.addStretch(1)

        fav_button = QPushButton("★" if word.is_favorite else "☆")
        fav_button.setObjectName("AccentIconButton")
        fav_button.clicked.connect(lambda: self.favorite_toggled.emit(word.id))
        header.addWidget(fav_button)

        delete_button = QPushButton("🗑")
        delete_button.setObjectName("AccentIconButton")
        delete_button.clicked.connect(lambda: self.delete_requested.emit(word.id))
        header.addWidget(delete_button)

        self.content_layout.addLayout(header)

        audio_row = QHBoxLayout()
        uk_button = QPushButton("▶ UK")
        uk_button.setEnabled(bool(word.audio_uk_path))
        uk_button.clicked.connect(lambda: self.play_uk_requested.emit(word.id))
        us_button = QPushButton("▶ US")
        us_button.setEnabled(bool(word.audio_us_path))
        us_button.clicked.connect(lambda: self.play_us_requested.emit(word.id))
        audio_row.addWidget(uk_button)
        audio_row.addWidget(us_button)
        meta = QLabel(f"CEFR: {word.cefr_level.value.upper()}  ·  Source: {word.source.value}")
        meta.setObjectName("MutedLabel")
        audio_row.addWidget(meta)
        audio_row.addStretch(1)
        self.content_layout.addLayout(audio_row)

        self.content_layout.addWidget(PersianMeaningBanner(word))

        if word.image_path:
            image_label = QLabel()
            pixmap = QPixmap(word.image_path)
            if not pixmap.isNull():
                image_label.setPixmap(
                    pixmap.scaledToWidth(320, Qt.TransformationMode.SmoothTransformation)
                )
            image_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self.content_layout.addWidget(image_label)

        if word.senses:
            self.content_layout.addWidget(SensesWidget(list(word.senses)))

        word_family_section = WordFamilySection(word)
        word_family_section.related_word_clicked.connect(self.related_word_clicked.emit)
        self.content_layout.addWidget(word_family_section)

        self.content_layout.addWidget(EtymologySection(word))

        if word.tags:
            tags_label = QLabel("Tags: " + ", ".join(t.name for t in word.tags))
            tags_label.setObjectName("MutedLabel")
            self.content_layout.addWidget(tags_label)

        self.content_layout.addStretch(1)
        self.content.updateGeometry()
        self.content_layout.activate()
