"""
Unofficial, keyless Google Translate provider.

This calls the same undocumented endpoint Google Translate's own web
widget uses (`translate.googleapis.com/translate_a/single`) — the same
mechanism relied on by widely-used libraries like `googletrans` and
`deep-translator`. No API key, no billing account, no sign-up: it's
free because it's the public web frontend's own request, not the paid
Cloud Translation API.

Trade-off, stated plainly: this is an unofficial endpoint. Google does
not document or guarantee it, and could change its shape or rate-limit
it without notice. For a desktop app doing occasional, human-paced
translation requests (one word at a time, not bulk), this is the same
reliability profile relied on by the many popular open-source tools
built on it, and is placed first in the fallback chain specifically
because the officially "free" public services (LibreTranslate.com)
have become unreliable/quota-gated in practice (see `LibreTranslateProvider`).
If a person configures a real Google Cloud API key, `GoogleTranslateProvider`
(the official, keyed one) is tried before this — see `TranslationService.from_settings`.
"""

from __future__ import annotations

import httpx

from app.core.exceptions import TranslationError
from app.services.translation.base import TranslationProvider

_ENDPOINT = "https://translate.googleapis.com/translate_a/single"

# A conservative cap: this endpoint tends to truncate or error on very
# long inputs. Longer text is truncated at a sentence-ish boundary
# rather than failing outright — a partial translation is more useful
# than none, and the word's English text is always preserved regardless.
_MAX_CHARS = 1800


class GoogleTranslateFreeProvider(TranslationProvider):
    def __init__(self, *, timeout: float = 10.0) -> None:
        self._timeout = timeout

    async def translate(self, text: str) -> str:
        payload = text if len(text) <= _MAX_CHARS else text[:_MAX_CHARS].rsplit(" ", 1)[0]
        params = {
            "client": "gtx",
            "sl": "en",
            "tl": "fa",
            "dt": "t",
            "q": payload,
        }
        headers = {"User-Agent": "Mozilla/5.0 (compatible; LexiconAI/0.1)"}
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    _ENDPOINT, params=params, headers=headers, timeout=self._timeout
                )
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise TranslationError(f"Google Translate (free) failed for text: {text!r}", cause=exc) from exc

        return self._parse_response(data, original_text=text)

    @staticmethod
    def _parse_response(data, *, original_text: str) -> str:
        try:
            segments = data[0]
            translated = "".join(segment[0] for segment in segments if segment and segment[0])
        except (IndexError, TypeError, KeyError) as exc:
            raise TranslationError(
                f"Google Translate (free) returned an unexpected response shape for: {original_text!r}",
                cause=exc,
            ) from exc

        if not translated.strip():
            raise TranslationError(f"Google Translate (free) returned an empty result for: {original_text!r}")
        return translated
