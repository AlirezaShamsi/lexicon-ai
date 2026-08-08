"""
Free Dictionary API provider (https://dictionaryapi.dev).

No API key required — this is the default, always-available provider
and the first link in the fallback chain.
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


class FreeDictionaryProvider(DictionaryProvider):
    source = DictionarySource.FREE_DICTIONARY

    def __init__(self, base_url: str, *, timeout: float = 10.0, client: httpx.AsyncClient | None = None) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client = client

    async def fetch(self, word: str) -> WordData:
        url = f"{self._base_url}/{word.strip().lower()}"
        try:
            if self._client is not None:
                response = await self._client.get(url, timeout=self._timeout)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.get(url, timeout=self._timeout)
        except httpx.TimeoutException as exc:
            raise APITimeoutError(f"Free Dictionary API timed out for '{word}'", cause=exc) from exc
        except httpx.HTTPError as exc:
            raise NetworkError(f"Free Dictionary API request failed for '{word}'", cause=exc) from exc

        if response.status_code == 404:
            raise WordNotFoundError(f"'{word}' was not found in Free Dictionary API")
        if response.status_code == 429:
            from app.core.exceptions import RateLimitExceededError

            raise RateLimitExceededError("Free Dictionary API rate limit exceeded")
        response.raise_for_status()

        payload = response.json()
        if not payload:
            raise WordNotFoundError(f"'{word}' returned an empty result")

        return self._parse(word, payload)

    def _parse(self, word: str, payload: list[dict]) -> WordData:
        entry = payload[0]
        display_form = entry.get("word", word)

        ipa = None
        audio_uk = None
        audio_us = None
        for phonetic in entry.get("phonetics", []):
            text = phonetic.get("text")
            audio = phonetic.get("audio") or ""
            if text and not ipa:
                ipa = text
            if audio:
                if "-uk" in audio or "_gb" in audio:
                    audio_uk = audio_uk or audio
                elif "-us" in audio or "_us" in audio:
                    audio_us = audio_us or audio
                elif not audio_uk:
                    audio_uk = audio

        senses: list[SenseData] = []
        for meaning in entry.get("meanings", []):
            pos = _POS_MAP.get(meaning.get("partOfSpeech", ""), PartOfSpeech.UNKNOWN)
            meaning_synonyms = list(meaning.get("synonyms", []))
            meaning_antonyms = list(meaning.get("antonyms", []))
            for definition in meaning.get("definitions", []):
                senses.append(
                    SenseData(
                        part_of_speech=pos,
                        definition_en=definition.get("definition", ""),
                        example_en=definition.get("example"),
                        synonyms=list(definition.get("synonyms", [])) or meaning_synonyms,
                        antonyms=list(definition.get("antonyms", [])) or meaning_antonyms,
                    )
                )

        if not senses:
            raise WordNotFoundError(f"'{word}' had no usable definitions")

        image_query = display_form if senses[0].part_of_speech == PartOfSpeech.NOUN else None

        return WordData(
            headword=word.strip().lower(),
            display_form=display_form,
            ipa=ipa,
            audio_uk_url=audio_uk,
            audio_us_url=audio_us,
            senses=senses,
            source=self.source,
            image_query=image_query,
        )
