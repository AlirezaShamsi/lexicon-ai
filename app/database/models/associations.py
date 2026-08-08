"""
Association (join) tables for many-to-many relationships.

Kept as plain `Table` objects (rather than mapped classes) since neither
association carries its own attributes beyond the two foreign keys.
"""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, Table

from app.database.base import Base

word_tags = Table(
    "word_tags",
    Base.metadata,
    Column("word_id", ForeignKey("words.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)
