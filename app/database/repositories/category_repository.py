"""Category repository."""

from __future__ import annotations

from sqlalchemy import select

from app.database.models.category import Category
from app.database.repositories.base import BaseRepository


class CategoryRepository(BaseRepository[Category]):
    model = Category

    def get_by_name(self, name: str) -> Category | None:
        stmt = select(Category).where(Category.name == name.strip())
        return self.session.execute(stmt).scalar_one_or_none()

    def get_or_create(self, name: str, *, color_hex: str | None = None) -> Category:
        existing = self.get_by_name(name)
        if existing:
            return existing
        return self.add(Category(name=name.strip(), color_hex=color_hex))
