"""
The central `Word` model.

Deliberately "thin": raw lexical content (definitions, examples,
synonyms) lives on `WordSense`; scheduling lives on `ReviewState`;
history lives on `ReviewLog`. `Word` itself holds identity, pronunciation,
media paths, and provenance metadata.
"""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum as SAEnum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import CEFRLevel, DictionarySource
from app.database.base import Base, TimestampMixin
from app.database.models.associations import word_tags

if TYPE_CHECKING:
    from app.database.models.category import Category
    from app.database.models.review import ReviewLog, ReviewState
    from app.database.models.sense import WordSense
    from app.database.models.tag import Tag


class Word(TimestampMixin, Base):
    """A single vocabulary entry, cached permanently once fetched."""

    __tablename__ = "words"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Identity — stored lowercase; original casing kept for display.
    headword: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    display_form: Mapped[str] = mapped_column(String(100))

    # Pronunciation
    ipa: Mapped[str | None] = mapped_column(String(100), default=None)
    audio_uk_path: Mapped[str | None] = mapped_column(Text, default=None)
    audio_us_path: Mapped[str | None] = mapped_column(Text, default=None)
    audio_uk_url: Mapped[str | None] = mapped_column(Text, default=None)
    audio_us_url: Mapped[str | None] = mapped_column(Text, default=None)

    # Media
    image_path: Mapped[str | None] = mapped_column(Text, default=None)

    # Metadata
    cefr_level: Mapped[CEFRLevel] = mapped_column(
        SAEnum(CEFRLevel, native_enum=False, length=10), default=CEFRLevel.UNKNOWN
    )
    frequency_score: Mapped[float | None] = mapped_column(Float, default=None)
    source: Mapped[DictionarySource] = mapped_column(
        SAEnum(DictionarySource, native_enum=False, length=30), default=DictionarySource.MANUAL
    )
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    date_added: Mapped[dt.datetime] = mapped_column(
        default=lambda: dt.datetime.utcnow()
    )

    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), default=None, index=True
    )

    # Persian: a single combined, prominent Persian meaning covering every
    # sense (e.g. "1. دقیق  2. موشکاف"), plus an optional richer explanatory
    # paragraph. Per-sense meanings still live on `WordSense.meaning_fa`;
    # these are the "at a glance" / CSV-friendly rollups.
    persian_meaning_combined: Mapped[str | None] = mapped_column(Text, default=None)
    persian_explanation: Mapped[str | None] = mapped_column(Text, default=None)

    # Word family: real, sourced related forms (see WordFamilyService).
    # Stored as a JSON-encoded list; never fabricated — empty/None means
    # "no reliable relations were found", not "none exist".
    word_family_json: Mapped[str | None] = mapped_column(Text, default=None)

    # Etymology: mirrors `EtymologyData`. `etymology_available` is the
    # authoritative flag — the UI/CSV show "Etymology unavailable" when
    # False, regardless of whether the text fields happen to be empty.
    etymology_available: Mapped[bool] = mapped_column(Boolean, default=False)
    etymology_origin: Mapped[str | None] = mapped_column(String(50), default=None)
    etymology_prefix: Mapped[str | None] = mapped_column(String(50), default=None)
    etymology_root: Mapped[str | None] = mapped_column(String(50), default=None)
    etymology_suffix: Mapped[str | None] = mapped_column(String(50), default=None)
    etymology_root_meaning: Mapped[str | None] = mapped_column(String(200), default=None)
    etymology_notes: Mapped[str | None] = mapped_column(Text, default=None)
    etymology_source: Mapped[str | None] = mapped_column(String(50), default=None)

    # --- Relationships -----------------------------------------------------
    category: Mapped["Category | None"] = relationship(back_populates="words")
    tags: Mapped[list["Tag"]] = relationship(secondary=word_tags, back_populates="words")
    senses: Mapped[list["WordSense"]] = relationship(
        back_populates="word",
        cascade="all, delete-orphan",
        order_by="WordSense.order_index",
    )
    review_state: Mapped["ReviewState | None"] = relationship(
        back_populates="word", cascade="all, delete-orphan", uselist=False
    )
    review_logs: Mapped[list["ReviewLog"]] = relationship(
        back_populates="word", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Word(id={self.id!r}, headword={self.headword!r})"

    @property
    def word_family(self) -> list[str]:
        """Deserialize `word_family_json` into a list, defaulting to empty."""
        import json

        if not self.word_family_json:
            return []
        try:
            return json.loads(self.word_family_json)
        except (ValueError, TypeError):
            return []

    @word_family.setter
    def word_family(self, forms: list[str]) -> None:
        import json

        self.word_family_json = json.dumps(forms, ensure_ascii=False) if forms else None
