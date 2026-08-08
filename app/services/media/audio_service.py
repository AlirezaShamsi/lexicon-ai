"""
Audio download/cache service.

Downloads pronunciation audio exactly once per (word, accent) and stores
it under `AppPaths.audio_dir`; subsequent plays reuse the local file, so
the "never request it twice" requirement is enforced at this layer
rather than relying on callers to remember.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import httpx

from app.core.exceptions import AudioDownloadError
from app.core.paths import AppPaths

logger = logging.getLogger(__name__)


class AudioService:
    def __init__(self, paths: AppPaths, *, timeout: float = 10.0) -> None:
        self._paths = paths
        self._timeout = timeout

    def _target_path(self, word: str, accent: str, url: str) -> Path:
        ext = Path(url.split("?")[0]).suffix or ".mp3"
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
        filename = f"{word.strip().lower()}_{accent}_{digest}{ext}"
        return self._paths.audio_dir / filename

    async def download_if_needed(self, word: str, accent: str, url: str | None) -> str | None:
        """Download `url` to the local cache and return its path as a string.

        Returns None if `url` is falsy (provider had no audio for this
        accent) — this is not an error, just missing data.
        """
        if not url:
            return None

        target = self._target_path(word, accent, url)
        if target.exists():
            return str(target)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, timeout=self._timeout, follow_redirects=True)
            response.raise_for_status()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(response.content)
            return str(target)
        except httpx.HTTPError as exc:
            logger.warning("Audio download failed for '%s' (%s): %s", word, accent, exc)
            raise AudioDownloadError(f"Could not download {accent} audio for '{word}'", cause=exc) from exc
