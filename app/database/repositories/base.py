"""
Generic base repository.

Implements the Repository pattern: the rest of the application (services,
UI view-models) talks to repositories, never to `Session` or raw SQL
directly. This keeps SQLAlchemy an implementation detail that could be
swapped out without touching business logic, and makes repositories
trivial to mock in unit tests.
"""

from __future__ import annotations

from typing import Generic, Sequence, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import RecordNotFoundError

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    """CRUD operations shared by every concrete repository.

    A repository does *not* own a session; it receives one per call and
    leaves transaction boundaries (commit/rollback) to the caller via
    `Database.session_scope()`. This keeps repositories composable —
    several can participate in the same transaction.
    """

    model: type[ModelT]

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, entity_id: int) -> ModelT | None:
        return self.session.get(self.model, entity_id)

    def require_by_id(self, entity_id: int) -> ModelT:
        entity = self.get_by_id(entity_id)
        if entity is None:
            raise RecordNotFoundError(
                f"{self.model.__name__} with id={entity_id} was not found"
            )
        return entity

    def list_all(self) -> Sequence[ModelT]:
        return self.session.execute(select(self.model)).scalars().all()

    def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        self.session.flush()
        return entity

    def delete(self, entity: ModelT) -> None:
        self.session.delete(entity)
        self.session.flush()

    def count(self) -> int:
        from sqlalchemy import func

        return self.session.execute(
            select(func.count()).select_from(self.model)
        ).scalar_one()
