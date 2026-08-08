"""Category model — a single, user-defined grouping a word belongs to."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.database.models.word import Word


class Category(TimestampMixin, Base):
    """A user-facing grouping such as 'Business English' or 'IELTS'."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    color_hex: Mapped[str | None] = mapped_column(String(7), default=None)

    words: Mapped[list["Word"]] = relationship(back_populates="category")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Category(id={self.id!r}, name={self.name!r})"
