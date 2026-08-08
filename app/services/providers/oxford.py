"""
Oxford Dictionaries API provider.

Requires `OXFORD_APP_ID` / `OXFORD_APP_KEY`. Kept intentionally close in
shape to `FreeDictionaryProvider` so the registry can treat every
provider identically.
"""

from __future__ import annotations

import logging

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
    "determiner": PartOfSpeech.DETERMINER,
}


class OxfordProvider(DictionaryProvider):
    source = DictionarySource.OXFORD

    def __init__(
        self,
        app_id: str | None,
        app_key: str | None,
        base_url: str,
        *,
        timeout: float = 10.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._app_id = app_id
        self._app_key = app_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client

    def is_configured(self) -> bool:
        return bool(self._app_id and self._app_key)

    async def fetch(self, word: str) -> WordData:
        url = f"{self._base_url}/entries/en-gb/{word.strip().lower()}"
        headers = {"app_id": self._app_id or "", "app_key": self._app_key or ""}
        try:
            if self._client is not None:
                response = await self._client.get(url, headers=headers, timeout=self._timeout)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.get(url, headers=headers, timeout=self._timeout)
        except httpx.TimeoutException as exc:
            raise APITimeoutError(f"Oxford API timed out for '{word}'", cause=exc) from exc
        except httpx.HTTPError as exc:
            raise NetworkError(f"Oxford API request failed for '{word}'", cause=exc) from exc

        if response.status_code == 404:
            raise WordNotFoundError(f"'{word}' was not found in Oxford Dictionaries")
        if response.status_code == 429:
            from app.core.exceptions import RateLimitExceededError

            raise RateLimitExceededError("Oxford API rate limit exceeded")
        response.raise_for_status()

        return self._parse(word, response.json())

    def _parse(self, word: str, payload: dict) -> WordData:
        try:
            lex_entry = payload["results"][0]["lexicalEntries"][0]
        except (KeyError, IndexError) as exc:
            raise WordNotFoundError(f"'{word}' had an unexpected Oxford response shape") from exc

        display_form = payload["results"][0].get("word", word)
        pos = _POS_MAP.get(lex_entry.get("lexicalCategory", {}).get("id", ""), PartOfSpeech.UNKNOWN)

        ipa = None
        audio_uk = None
        for pron in lex_entry.get("pronunciations", []):
            ipa = ipa or pron.get("phoneticSpelling")
            audio_uk = audio_uk or pron.get("audioFile")

        senses: list[SenseData] = []
        for entry in lex_entry.get("entries", []):
            for sense in entry.get("senses", []):
                definitions = sense.get("definitions") or []
                if not definitions:
                    continue
                examples = sense.get("examples", [])
                synonyms = [s.get("text", "") for s in sense.get("synonyms", [])]
                antonyms = [s.get("text", "") for s in sense.get("antonyms", [])]
                senses.append(
                    SenseData(
                        part_of_speech=pos,
                        definition_en=definitions[0],
                        example_en=examples[0]["text"] if examples else None,
                        synonyms=[s for s in synonyms if s],
                        antonyms=[a for a in antonyms if a],
                    )
                )

        if not senses:
            raise WordNotFoundError(f"'{word}' had no usable Oxford definitions")

        image_query = display_form if pos == PartOfSpeech.NOUN else None

        return WordData(
            headword=word.strip().lower(),
            display_form=display_form,
            ipa=ipa,
            audio_uk_url=audio_uk,
            senses=senses,
            source=self.source,
            image_query=image_query,
        )
