"""LibreTranslate provider — free/self-hostable fallback, no key required."""

from __future__ import annotations

import httpx

from app.core.exceptions import TranslationError
from app.services.translation.base import TranslationProvider


class LibreTranslateProvider(TranslationProvider):
    def __init__(self, base_url: str, *, timeout: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    async def translate(self, text: str) -> str:
        url = f"{self._base_url}/translate"
        payload = {"q": text, "source": "en", "target": "fa", "format": "text"}
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(url, json=payload, timeout=self._timeout)
            response.raise_for_status()
            data = response.json()
            return data["translatedText"]
        except (httpx.HTTPError, KeyError) as exc:
            raise TranslationError(f"LibreTranslate failed for text: {text!r}", cause=exc) from exc
