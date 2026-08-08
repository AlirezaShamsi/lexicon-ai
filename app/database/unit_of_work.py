"""
Unit of Work pattern.

Services almost always need more than one repository within a single
atomic transaction (e.g. adding a `Word` *and* its `ReviewState` *and*
resolving `Tag` rows). `UnitOfWork` wraps `Database.session_scope()` and
hands out every repository bound to the same `Session`, so a service can
do:

    with uow_factory() as uow:
        word = uow.words.add(Word(...))
        uow.reviews.get_or_create(word.id)
        # commit happens automatically on clean exit

This keeps repositories simple (no transaction management) while giving
the service layer a single, ergonomic entry point.
"""

from __future__ import annotations

from types import TracebackType
from typing import Callable

from app.database.repositories.category_repository import CategoryRepository
from app.database.repositories.review_repository import ReviewRepository
from app.database.repositories.tag_repository import TagRepository
from app.database.repositories.word_repository import WordRepository
from app.database.session import Database


class UnitOfWork:
    """A single transactional boundary exposing all repositories."""

    def __init__(self, database: Database) -> None:
        self._database = database
        self._session_cm = database.session_scope()

    def __enter__(self) -> "UnitOfWork":
        session = self._session_cm.__enter__()
        self.words = WordRepository(session)
        self.categories = CategoryRepository(session)
        self.tags = TagRepository(session)
        self.reviews = ReviewRepository(session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._session_cm.__exit__(exc_type, exc_value, traceback)


UnitOfWorkFactory = Callable[[], UnitOfWork]


def make_unit_of_work_factory(database: Database) -> UnitOfWorkFactory:
    """Returns a zero-arg callable that produces a fresh `UnitOfWork`.

    Passed into services via dependency injection so tests can supply a
    factory bound to an in-memory SQLite database.
    """

    def _factory() -> UnitOfWork:
        return UnitOfWork(database)

    return _factory
