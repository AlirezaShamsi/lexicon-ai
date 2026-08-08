"""Tag repository."""

from __future__ import annotations

from sqlalchemy import select

from app.database.models.tag import Tag
from app.database.repositories.base import BaseRepository


class TagRepository(BaseRepository[Tag]):
    model = Tag

    def get_by_name(self, name: str) -> Tag | None:
        stmt = select(Tag).where(Tag.name == name.strip().lower())
        return self.session.execute(stmt).scalar_one_or_none()

    def get_or_create(self, name: str) -> Tag:
        normalized = name.strip().lower()
        existing = self.get_by_name(normalized)
        if existing:
            return existing
        return self.add(Tag(name=normalized))
