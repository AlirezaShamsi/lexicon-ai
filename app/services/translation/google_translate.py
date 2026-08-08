"""Google Cloud Translation API (v2) provider."""

from __future__ import annotations

import httpx

from app.core.exceptions import TranslationError
from app.services.translation.base import TranslationProvider

_ENDPOINT = "https://translation.googleapis.com/language/translate/v2"


class GoogleTranslateProvider(TranslationProvider):
    def __init__(self, api_key: str | None, *, timeout: float = 10.0) -> None:
        self._api_key = api_key
        self._timeout = timeout

    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def translate(self, text: str) -> str:
        params = {
            "q": text,
            "target": "fa",
            "source": "en",
            "format": "text",
            "key": self._api_key,
        }
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(_ENDPOINT, params=params, timeout=self._timeout)
            response.raise_for_status()
            data = response.json()
            return data["data"]["translations"][0]["translatedText"]
        except (httpx.HTTPError, KeyError, IndexError) as exc:
            raise TranslationError(f"Google Translate failed for text: {text!r}", cause=exc) from exc
