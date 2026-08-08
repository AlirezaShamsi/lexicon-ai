"""
Lightweight auto-migration for SQLite.

`Database.create_all()` (via SQLAlchemy's `metadata.create_all`) only
creates *missing tables* — it silently does nothing to an existing table
whose columns no longer match the current ORM models. Since this project
doesn't (yet) carry a full Alembic migration chain, this module closes
that gap for the common case (adding new nullable columns) so a person
upgrading from an older build never loses their existing `lexicon.db`.

This intentionally only ever *adds* columns; it never drops, renames, or
alters existing ones — the failure mode of "does nothing" is always
safe, whereas destructive auto-migration is not.
"""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.database.base import Base

logger = logging.getLogger(__name__)

# Maps SQLAlchemy column Python types to SQLite column type affinities,
# for the `ALTER TABLE ... ADD COLUMN` statements this module generates.
_TYPE_AFFINITY = {
    "VARCHAR": "TEXT", "TEXT": "TEXT", "BOOLEAN": "BOOLEAN",
    "INTEGER": "INTEGER", "FLOAT": "FLOAT", "DATETIME": "DATETIME",
}


def auto_migrate(engine: Engine) -> list[str]:
    """Add any ORM-defined columns missing from the live SQLite schema.

    Returns the list of "table.column" identifiers that were added, for
    logging/diagnostics. Safe to call on every startup — it's a no-op
    once the schema is caught up.
    """
    inspector = inspect(engine)
    added: list[str] = []

    existing_tables = set(inspector.get_table_names())

    with engine.begin() as connection:
        for table in Base.metadata.sorted_tables:
            if table.name not in existing_tables:
                continue  # create_all() will have already created this fresh table

            existing_columns = {col["name"] for col in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in existing_columns:
                    continue

                column_type = column.type.compile(dialect=engine.dialect)
                affinity = _TYPE_AFFINITY.get(column_type.split("(")[0].upper(), "TEXT")
                nullable_clause = "" if column.nullable else " NOT NULL DEFAULT ''"

                ddl = f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {affinity}{nullable_clause}'
                logger.info("Auto-migrating schema: %s", ddl)
                connection.execute(text(ddl))
                added.append(f"{table.name}.{column.name}")

    if added:
        logger.info("Auto-migration added %d column(s): %s", len(added), ", ".join(added))
    return added
