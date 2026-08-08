"""Tag model — free-form, many-to-many labels a word can carry."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin
from app.database.models.associations import word_tags

if TYPE_CHECKING:
    from app.database.models.word import Word


class Tag(TimestampMixin, Base):
    """A free-form label, e.g. 'phrasal-verb' or 'exam-2026'."""

    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, index=True)

    words: Mapped[list["Word"]] = relationship(secondary=word_tags, back_populates="tags")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Tag(id={self.id!r}, name={self.name!r})"
