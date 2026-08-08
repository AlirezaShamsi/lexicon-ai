"""
Database engine and session lifecycle management.

Design notes
------------
* SQLite is accessed from a single desktop process, but Qt worker threads
  (see app/services) will each open their own connection; `check_same_thread`
  is disabled and pooling is left to SQLAlchemy's default `NullPool`-like
  behavior for file databases, which is safe as long as every session is
  short-lived and obtained through `session_scope()`.
* Foreign keys are off by default in SQLite; we turn them on per-connection
  via an event hook so that `ON DELETE CASCADE` in the models is honored.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import DatabaseCorruptionError, DatabaseError
from app.database.base import Base

logger = logging.getLogger(__name__)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:  # noqa: ANN001
    """Enable SQLite foreign-key enforcement on every new connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class Database:
    """Owns the SQLAlchemy engine and session factory for one SQLite file."""

    def __init__(self, database_path: Path, *, echo: bool = False) -> None:
        self.database_path = database_path
        self._engine = self._build_engine(database_path, echo=echo)
        self._session_factory = sessionmaker(
            bind=self._engine, autoflush=False, expire_on_commit=False
        )

    @staticmethod
    def _build_engine(database_path: Path, *, echo: bool) -> Engine:
        from sqlalchemy import create_engine

        database_path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{database_path}"
        return create_engine(url, echo=echo, connect_args={"check_same_thread": False})

    @property
    def engine(self) -> Engine:
        return self._engine

    def create_all(self) -> None:
        """Create every table declared on `Base` if it does not exist.

        For a portfolio-grade app, Alembic migrations (see /migrations,
        added alongside the first schema change) are the long-term answer;
        `create_all` remains useful for fresh installs and tests. After
        creating any brand-new tables, `auto_migrate` patches any *existing*
        tables (e.g. an older `lexicon.db` from a previous build) with any
        columns the current ORM models added since — see
        `app/database/migrations.py` for why this is needed and what it
        deliberately does not do (never drops/alters, only adds).
        """
        Base.metadata.create_all(self._engine)
        from app.database.migrations import auto_migrate

        auto_migrate(self._engine)

    def check_integrity(self) -> bool:
        """Run SQLite's built-in `PRAGMA integrity_check`.

        Returns True if the database file is healthy. Callers should
        catch a False result and offer the user a restore-from-backup flow.
        """
        with self._engine.connect() as conn:
            result = conn.exec_driver_sql("PRAGMA integrity_check").scalar()
        healthy = result == "ok"
        if not healthy:
            logger.error("SQLite integrity check failed: %s", result)
        return healthy

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """Provide a transactional session as a context manager.

        Commits on success, rolls back and re-raises (wrapped) on failure.
        This is the *only* sanctioned way to obtain a `Session` outside
        of tests, keeping transaction boundaries consistent everywhere.
        """
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except DatabaseError:
            session.rollback()
            raise
        except Exception as exc:  # noqa: BLE001 - convert to a typed error
            session.rollback()
            logger.exception("Unhandled database error")
            raise DatabaseCorruptionError(str(exc), cause=exc) from exc
        finally:
            session.close()


def create_database(database_path: Path, *, echo: bool = False) -> Database:
    """Factory used by the composition root (app/main.py / DI container)."""
    db = Database(database_path, echo=echo)
    db.create_all()
    return db
