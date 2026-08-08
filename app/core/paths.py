"""
Cross-platform filesystem locations.

All persistent, user-specific data (database, cached audio/images, logs,
backups, exports) lives under a single OS-appropriate "app data" root so
that:

* PyInstaller-built executables never write next to a read-only install
  location.
* Uninstalling/reinstalling the app doesn't silently orphan user data.
* Tests can override the root via `LEXICON_DATA_DIR` / `APP_DATA_DIR`.

Layout
------
<data_dir>/
├── lexicon.db
├── images/
├── audio/
├── backups/
├── exports/
└── logs/
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from app.core.constants import (
    AppMeta,
    SUBDIR_AUDIO,
    SUBDIR_BACKUPS,
    SUBDIR_EXPORTS,
    SUBDIR_IMAGES,
    SUBDIR_LOGS,
)


def _default_data_dir() -> Path:
    """Resolve the OS-conventional per-user application data directory."""
    if override := os.environ.get("APP_DATA_DIR"):
        return Path(override).expanduser()

    if sys.platform == "win32":
        base = os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))
        return Path(base) / AppMeta.ORG_NAME / AppMeta.NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / AppMeta.NAME
    # Linux and other POSIX: follow the XDG Base Directory spec.
    xdg_data_home = os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))
    return Path(xdg_data_home) / AppMeta.ORG_NAME.lower()


class AppPaths:
    """Resolves and lazily creates every directory the app writes to."""

    def __init__(self, root: Path | None = None) -> None:
        self.root: Path = root or _default_data_dir()
        self.images_dir = self.root / SUBDIR_IMAGES
        self.audio_dir = self.root / SUBDIR_AUDIO
        self.backups_dir = self.root / SUBDIR_BACKUPS
        self.exports_dir = self.root / SUBDIR_EXPORTS
        self.logs_dir = self.root / SUBDIR_LOGS
        self.database_path = self.root / AppMeta.DB_FILENAME

    def ensure_directories(self) -> None:
        """Create every managed directory if it does not already exist."""
        for directory in (
            self.root,
            self.images_dir,
            self.audio_dir,
            self.backups_dir,
            self.exports_dir,
            self.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


# Module-level singleton used throughout the app unless a test overrides it.
app_paths = AppPaths()
