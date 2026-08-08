"""
Database backup/restore service.

SQLite backups are done via the sqlite3 online backup API (through
SQLAlchemy's raw DBAPI connection) rather than a plain file copy, so a
backup taken while the app is running is always transactionally
consistent.
"""

from __future__ import annotations

import datetime as dt
import shutil
import sqlite3
from pathlib import Path

from app.core.exceptions import DatabaseCorruptionError, ImportExportError
from app.core.paths import AppPaths
from app.database.session import Database


class BackupService:
    def __init__(self, database: Database, paths: AppPaths) -> None:
        self._database = database
        self._paths = paths

    def create_backup(self, destination: Path | None = None) -> Path:
        timestamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        destination = destination or (self._paths.backups_dir / f"lexicon_backup_{timestamp}.db")
        destination.parent.mkdir(parents=True, exist_ok=True)

        try:
            source_conn = sqlite3.connect(str(self._database.database_path))
            dest_conn = sqlite3.connect(str(destination))
            with dest_conn:
                source_conn.backup(dest_conn)
            source_conn.close()
            dest_conn.close()
        except sqlite3.Error as exc:
            raise ImportExportError(f"Backup failed: {exc}", cause=exc) from exc

        return destination

    def restore_backup(self, backup_path: Path) -> None:
        if not backup_path.exists():
            raise ImportExportError(f"Backup file not found: {backup_path}")

        try:
            verify_conn = sqlite3.connect(str(backup_path))
            result = verify_conn.execute("PRAGMA integrity_check").fetchone()
            verify_conn.close()
            if not result or result[0] != "ok":
                raise DatabaseCorruptionError(f"Backup file failed integrity check: {backup_path}")
        except sqlite3.Error as exc:
            raise ImportExportError(f"Could not verify backup file: {exc}", cause=exc) from exc

        # Safety net: back up the *current* database before overwriting it.
        safety_copy = self._paths.backups_dir / "pre_restore_safety.db"
        shutil.copy2(self._database.database_path, safety_copy)

        shutil.copy2(backup_path, self._database.database_path)

    def list_backups(self) -> list[Path]:
        return sorted(self._paths.backups_dir.glob("lexicon_backup_*.db"), reverse=True)
