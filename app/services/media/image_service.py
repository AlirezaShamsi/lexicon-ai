"""
Representative image lookup/cache service.

Uses Unsplash (preferred) or Pexels as a source of one royalty-free
photo per concrete noun. Both are optional; if neither key is
configured, or the lookup fails, the word is simply saved without an
image (non-fatal, matches "whenever possible" in the spec).
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import httpx

from app.core.config import Settings
from app.core.exceptions import ImageDownloadError
from app.core.paths import AppPaths

logger = logging.getLogger(__name__)

_UNSPLASH_SEARCH_URL = "https://api.unsplash.com/search/photos"
_PEXELS_SEARCH_URL = "https://api.pexels.com/v1/search"


class ImageService:
    def __init__(self, settings: Settings, paths: AppPaths) -> None:
        self._settings = settings
        self._paths = paths
        self._timeout = settings.http_timeout_seconds

    def _target_path(self, query: str) -> Path:
        digest = hashlib.sha1(query.encode("utf-8")).hexdigest()[:10]
        return self._paths.images_dir / f"{query.strip().lower()}_{digest}.jpg"

    async def _search_unsplash(self, query: str) -> str | None:
        if not self._settings.unsplash_access_key:
            return None
        headers = {"Authorization": f"Client-ID {self._settings.unsplash_access_key}"}
        params = {"query": query, "per_page": 1, "orientation": "squarish"}
        async with httpx.AsyncClient() as client:
            response = await client.get(
                _UNSPLASH_SEARCH_URL, headers=headers, params=params, timeout=self._timeout
            )
        response.raise_for_status()
        results = response.json().get("results", [])
        if not results:
            return None
        return results[0]["urls"]["small"]

    async def _search_pexels(self, query: str) -> str | None:
        if not self._settings.pexels_api_key:
            return None
        headers = {"Authorization": self._settings.pexels_api_key}
        params = {"query": query, "per_page": 1}
        async with httpx.AsyncClient() as client:
            response = await client.get(
                _PEXELS_SEARCH_URL, headers=headers, params=params, timeout=self._timeout
            )
        response.raise_for_status()
        photos = response.json().get("photos", [])
        if not photos:
            return None
        return photos[0]["src"]["medium"]

    async def fetch_if_needed(self, query: str | None) -> str | None:
        """Find, download, and cache one representative image for `query`.

        Returns the local file path, or None if no query was given, no
        provider is configured, or nothing was found (never raises for
        those cases — only a genuine download failure raises).
        """
        if not query:
            return None

        target = self._target_path(query)
        if target.exists():
            return str(target)

        image_url = None
        try:
            image_url = await self._search_unsplash(query) or await self._search_pexels(query)
        except httpx.HTTPError as exc:
            logger.warning("Image search failed for '%s': %s", query, exc)
            return None

        if not image_url:
            return None

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(image_url, timeout=self._timeout, follow_redirects=True)
            response.raise_for_status()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(response.content)
            return str(target)
        except httpx.HTTPError as exc:
            raise ImageDownloadError(f"Could not download image for '{query}'", cause=exc) from exc
