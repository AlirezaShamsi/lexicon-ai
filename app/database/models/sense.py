"""
Word sense and lexical-relation models.

A single headword (e.g. "light") can have several distinct senses
(noun: illumination; adjective: not heavy). Each `WordSense` carries its
own definition, Persian meaning, example sentence, and translation, so
the UI can present multiple meaning cards for one word. Synonyms and
antonyms are attached per-sense via `WordRelation`, since a synonym of
one sense is rarely a synonym of another.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import PartOfSpeech
from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.database.models.word import Word


class WordSense(TimestampMixin, Base):
    """One distinct meaning of a word for a specific part of speech."""

    __tablename__ = "word_senses"

    id: Mapped[int] = mapped_column(primary_key=True)
    word_id: Mapped[int] = mapped_column(ForeignKey("words.id", ondelete="CASCADE"), index=True)

    part_of_speech: Mapped[PartOfSpeech] = mapped_column(
        SAEnum(PartOfSpeech, native_enum=False, length=20), default=PartOfSpeech.UNKNOWN
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0)

    definition_en: Mapped[str] = mapped_column(Text)
    meaning_fa: Mapped[str | None] = mapped_column(Text, default=None)

    example_en: Mapped[str | None] = mapped_column(Text, default=None)
    example_fa: Mapped[str | None] = mapped_column(Text, default=None)

    word: Mapped["Word"] = relationship(back_populates="senses")
    relations: Mapped[list["WordRelation"]] = relationship(
        back_populates="sense", cascade="all, delete-orphan"
    )

    @property
    def synonyms(self) -> list[str]:
        return [r.related_text for r in self.relations if r.relation_type == "synonym"]

    @property
    def antonyms(self) -> list[str]:
        return [r.related_text for r in self.relations if r.relation_type == "antonym"]

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"WordSense(id={self.id!r}, pos={self.part_of_speech!r})"


class WordRelation(Base):
    """A synonym or antonym attached to a specific `WordSense`."""

    __tablename__ = "word_relations"

    id: Mapped[int] = mapped_column(primary_key=True)
    sense_id: Mapped[int] = mapped_column(
        ForeignKey("word_senses.id", ondelete="CASCADE"), index=True
    )
    relation_type: Mapped[str] = mapped_column(String(10))  # "synonym" | "antonym"
    related_text: Mapped[str] = mapped_column(String(100))

    sense: Mapped["WordSense"] = relationship(back_populates="relations")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"WordRelation({self.relation_type}={self.related_text!r})"
