"""
SQLAlchemy declarative base and shared mixins.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base class for every ORM model in the application."""


class TimestampMixin:
    """Adds `created_at` / `updated_at` columns to a model.

    `updated_at` is maintained by the repository layer on write rather
    than a DB-side trigger, keeping the behavior explicit and portable
    across SQLite versions.

    Note on timezones: SQLite has no native timezone-aware datetime
    type, and round-tripping a tz-aware value through it silently
    strips the tzinfo on read. Rather than fight that, every datetime
    in this application is stored and compared as **naive UTC**
    (`datetime.utcnow()`), consistently, end to end. Never mix in
    `datetime.now(timezone.utc)` here — comparing an aware value against
    a naive one raises `TypeError` at query time.
    """

    created_at: Mapped[dt.datetime] = mapped_column(
        default=lambda: dt.datetime.utcnow()
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        default=lambda: dt.datetime.utcnow(),
        onupdate=lambda: dt.datetime.utcnow(),
    )
