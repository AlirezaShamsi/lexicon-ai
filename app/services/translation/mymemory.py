"""
MyMemory Translation API provider (https://mymemory.translated.net).

A genuinely free, keyless translation API intended for exactly this use
case (up to ~5000 words/day anonymously, more with a contact email).
Used here as a second independent fallback behind the unofficial Google
endpoint, so a single provider having a bad day doesn't leave every word
untranslated.

MyMemory has two failure modes that look like success (HTTP 200) and
must be detected explicitly rather than trusted at face value:
  * Exceeding the free daily quota returns HTTP 200 with an English
    warning string *as if it were the translation* (e.g. "YOU USED ALL
    AVAILABLE FREE TRANSLATIONS FOR TODAY..."). Silently accepting this
    would corrupt the database with English "translations".
  * A too-long request is rejected with `responseStatus` != 200 inside
    a 200 response envelope, not via HTTP status.
"""

from __future__ import annotations

import httpx

from app.core.exceptions import TranslationError
from app.services.translation.base import TranslationProvider

_ENDPOINT = "https://api.mymemory.translated.net/get"
_MAX_CHARS = 490  # MyMemory's free-tier per-request limit is ~500 bytes.
_QUOTA_WARNING_MARKER = "MYMEMORY WARNING"


class MyMemoryProvider(TranslationProvider):
    def __init__(self, *, timeout: float = 10.0, contact_email: str | None = None) -> None:
        self._timeout = timeout
        self._contact_email = contact_email

    async def translate(self, text: str) -> str:
        payload = text if len(text) <= _MAX_CHARS else text[:_MAX_CHARS].rsplit(" ", 1)[0]
        params = {"q": payload, "langpair": "en|fa"}
        if self._contact_email:
            params["de"] = self._contact_email

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(_ENDPOINT, params=params, timeout=self._timeout)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise TranslationError(f"MyMemory failed for text: {text!r}", cause=exc) from exc

        return self._parse_response(data, original_text=text)

    @staticmethod
    def _parse_response(data: dict, *, original_text: str) -> str:
        response_data = data.get("responseData") or {}
        translated = response_data.get("translatedText", "")
        status = data.get("responseStatus")

        if status not in (200, "200") or not translated.strip():
            raise TranslationError(f"MyMemory returned no usable translation for: {original_text!r}")
        if _QUOTA_WARNING_MARKER in translated.upper():
            raise TranslationError("MyMemory daily free quota exhausted")

        return translated
