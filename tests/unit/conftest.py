"""Shared pytest fixtures for unit tests: an in-memory-backed test DB."""

from __future__ import annotations

import pathlib
import tempfile

import pytest

from app.database.session import create_database
from app.database.unit_of_work import make_unit_of_work_factory


@pytest.fixture
def uow_factory(tmp_path: pathlib.Path):
    db_path = tmp_path / "test.db"
    database = create_database(db_path)
    return make_unit_of_work_factory(database)
