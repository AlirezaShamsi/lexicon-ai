"""
Word repository — domain-specific queries on top of `BaseRepository`.
"""

from __future__ import annotations

import datetime as dt
from typing import Sequence

from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app.database.models.review import ReviewState
from app.database.models.sense import WordSense
from app.database.models.word import Word
from app.database.repositories.base import BaseRepository


class WordRepository(BaseRepository[Word]):
    """Persistence operations for `Word` and its eagerly-loaded relations."""

    model = Word

    def _eager_query(self):
        return select(Word).options(
            selectinload(Word.senses).selectinload(WordSense.relations),
            selectinload(Word.tags),
            selectinload(Word.category),
            selectinload(Word.review_state),
        )

    def list_all(self) -> Sequence[Word]:
        """Override base `list_all` to eagerly load relations.

        Every caller of `WordRepository.list_all()` (quiz generation,
        "All Words" view, CSV/Excel export) needs `senses`/`tags`/
        `category`/`review_state` populated *before* the session closes
        at the end of the `with uow_factory()` block — otherwise touching
        those attributes later raises `DetachedInstanceError`.
        """
        return self.session.execute(self._eager_query()).unique().scalars().all()

    def get_by_headword(self, headword: str) -> Word | None:
        """Case-insensitive exact lookup — the basis of the local cache.

        The service layer always checks this *before* hitting any
        network provider, so a word is only ever fetched from the
        internet once (per the caching requirement).
        """
        normalized = headword.strip().lower()
        stmt = self._eager_query().where(Word.headword == normalized)
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_by_id_eager(self, word_id: int) -> Word | None:
        stmt = self._eager_query().where(Word.id == word_id)
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def search(self, query: str, *, limit: int = 100) -> Sequence[Word]:
        """Search headwords and definitions for the vocabulary list panel."""
        like_pattern = f"%{query.strip().lower()}%"
        stmt = (
            self._eager_query()
            .join(Word.senses, isouter=True)
            .where(
                or_(
                    Word.headword.ilike(like_pattern),
                    Word.display_form.ilike(like_pattern),
                )
            )
            .distinct()
            .limit(limit)
        )
        return self.session.execute(stmt).unique().scalars().all()

    def list_favorites(self) -> Sequence[Word]:
        stmt = self._eager_query().where(Word.is_favorite.is_(True))
        return self.session.execute(stmt).unique().scalars().all()

    def list_by_category(self, category_id: int) -> Sequence[Word]:
        stmt = self._eager_query().where(Word.category_id == category_id)
        return self.session.execute(stmt).unique().scalars().all()

    def list_by_tag(self, tag_id: int) -> Sequence[Word]:
        from app.database.models.tag import Tag

        stmt = self._eager_query().join(Word.tags).where(Tag.id == tag_id)
        return self.session.execute(stmt).unique().scalars().all()

    def list_due_for_review(
        self, *, as_of: dt.datetime | None = None, limit: int | None = None
    ) -> Sequence[Word]:
        """Words whose `ReviewState.due_at` has passed — the review queue."""
        as_of = as_of or dt.datetime.utcnow()
        stmt = (
            self._eager_query()
            .join(Word.review_state)
            .where(ReviewState.due_at <= as_of)
            .order_by(ReviewState.due_at.asc())
        )
        if limit:
            stmt = stmt.limit(limit)
        return self.session.execute(stmt).unique().scalars().all()

    def list_recent(self, *, limit: int = 20) -> Sequence[Word]:
        stmt = self._eager_query().order_by(Word.date_added.desc()).limit(limit)
        return self.session.execute(stmt).unique().scalars().all()

    def exists(self, headword: str) -> bool:
        normalized = headword.strip().lower()
        stmt = select(Word.id).where(Word.headword == normalized)
        return self.session.execute(stmt).first() is not None
