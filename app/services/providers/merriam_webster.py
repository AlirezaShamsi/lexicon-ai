"""
Merriam-Webster Collegiate Dictionary API provider.

Requires `MERRIAM_WEBSTER_API_KEY`. M-W's response is a flat list that
mixes real entries with "did you mean" string suggestions when a word
isn't found — that mixed-type shape is handled explicitly below.
"""

from __future__ import annotations

import logging
import re

import httpx

from app.core.constants import DictionarySource, PartOfSpeech
from app.core.exceptions import APITimeoutError, NetworkError, WordNotFoundError
from app.services.dtos.word_data import SenseData, WordData
from app.services.providers.base import DictionaryProvider

logger = logging.getLogger(__name__)

_POS_MAP = {
    "noun": PartOfSpeech.NOUN,
    "verb": PartOfSpeech.VERB,
    "adjective": PartOfSpeech.ADJECTIVE,
    "adverb": PartOfSpeech.ADVERB,
    "pronoun": PartOfSpeech.PRONOUN,
    "preposition": PartOfSpeech.PREPOSITION,
    "conjunction": PartOfSpeech.CONJUNCTION,
    "interjection": PartOfSpeech.INTERJECTION,
}

_TOKEN_RE = re.compile(r"\{.*?\}")


def _clean(text: str) -> str:
    """Strip Merriam-Webster's `{it}...{/it}`-style formatting tokens."""
    return _TOKEN_RE.sub("", text).strip()


class MerriamWebsterProvider(DictionaryProvider):
    source = DictionarySource.MERRIAM_WEBSTER

    def __init__(
        self,
        api_key: str | None,
        base_url: str,
        *,
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client

    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def fetch(self, word: str) -> WordData:
        url = f"{self._base_url}/{word.strip().lower()}"
        params = {"key": self._api_key or ""}
        try:
            if self._client is not None:
                response = await self._client.get(url, params=params, timeout=self._timeout)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.get(url, params=params, timeout=self._timeout)
        except httpx.TimeoutException as exc:
            raise APITimeoutError(f"Merriam-Webster API timed out for '{word}'", cause=exc) from exc
        except httpx.HTTPError as exc:
            raise NetworkError(f"Merriam-Webster API request failed for '{word}'", cause=exc) from exc

        if response.status_code == 429:
            from app.core.exceptions import RateLimitExceededError

            raise RateLimitExceededError("Merriam-Webster API rate limit exceeded")
        response.raise_for_status()

        payload = response.json()
        if not payload or isinstance(payload[0], str):
            raise WordNotFoundError(f"'{word}' was not found in Merriam-Webster")

        return self._parse(word, payload)

    def _parse(self, word: str, payload: list[dict]) -> WordData:
        senses: list[SenseData] = []
        display_form = word
        ipa = None

        for entry in payload:
            if not isinstance(entry, dict):
                continue
            headword_info = entry.get("hwi", {})
            display_form = headword_info.get("hw", display_form).replace("*", "")
            ipa = ipa or headword_info.get("prs", [{}])[0].get("ipa")

            pos = _POS_MAP.get(entry.get("fl", ""), PartOfSpeech.UNKNOWN)
            for shortdef in entry.get("shortdef", []):
                senses.append(
                    SenseData(part_of_speech=pos, definition_en=_clean(shortdef))
                )

        if not senses:
            raise WordNotFoundError(f"'{word}' had no usable Merriam-Webster definitions")

        image_query = display_form if senses[0].part_of_speech == PartOfSpeech.NOUN else None

        return WordData(
            headword=word.strip().lower(),
            display_form=display_form,
            ipa=ipa,
            senses=senses,
            source=self.source,
            image_query=image_query,
        )
