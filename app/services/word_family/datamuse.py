"""
Datamuse-backed word-family provider.

Datamuse (https://www.datamuse.com/api/) is free, keyless, and exposes
no dedicated "derivational family" relation — so this provider derives a
candidate root via simple, transparent suffix-stripping, then queries
Datamuse's real spelling-wildcard search (`sp=root*`) for actual English
words sharing that root. Every returned word is real, dictionary-backed
data from Datamuse's corpus — nothing is invented — but the *grouping*
is a heuristic (common root prefix), not verified derivational
linguistics. This is documented to the user via the `source` label
("Datamuse (heuristic)") rather than presented as authoritative.

If nothing plausible is found, an empty list is returned — which the
service layer/UI render as "Word family unavailable", per spec.
"""

from __future__ import annotations

import logging

import httpx

from app.core.exceptions import APITimeoutError, NetworkError
from app.services.word_family.base import WordFamilyProvider

logger = logging.getLogger(__name__)

_API_URL = "https://api.datamuse.com/words"

# Longest-suffix-first so e.g. "-ations" strips before "-s" would.
_SUFFIXES = [
    "ications", "ication", "isation", "ization", "ations", "ation",
    "ivity", "ities", "ness", "ment", "ists", "ible", "able", "ical",
    "ing", "ers", "ors", "ive", "ity", "ist", "ful", "less", "ally",
    "es", "ed", "al", "ic", "er", "or", "s",
]
_MIN_STEM_LENGTH = 3
_MAX_RESULTS = 12


def _guess_stem(word: str) -> str:
    lowered = word.strip().lower()
    for suffix in _SUFFIXES:
        if lowered.endswith(suffix) and len(lowered) - len(suffix) >= _MIN_STEM_LENGTH:
            return lowered[: -len(suffix)]
    return lowered


class DatamuseWordFamilyProvider(WordFamilyProvider):
    def __init__(self, *, timeout: float = 10.0, client: httpx.AsyncClient | None = None) -> None:
        self._timeout = timeout
        self._client = client

    async def fetch(self, word: str) -> list[str]:
        lowered = word.strip().lower()
        stem = _guess_stem(lowered)
        params = {"sp": f"{stem}*", "max": 50, "md": "f"}

        try:
            if self._client is not None:
                response = await self._client.get(_API_URL, params=params, timeout=self._timeout)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.get(_API_URL, params=params, timeout=self._timeout)
        except httpx.TimeoutException as exc:
            raise APITimeoutError("Datamuse API timed out", cause=exc) from exc
        except httpx.HTTPError as exc:
            raise NetworkError("Datamuse API request failed", cause=exc) from exc
        response.raise_for_status()

        return self._filter_and_rank(lowered, stem, response.json())

    @staticmethod
    def _filter_and_rank(word: str, stem: str, payload: list[dict]) -> list[str]:
        max_length = len(stem) + 10
        candidates: list[tuple[float, str]] = []
        for entry in payload:
            text = entry.get("word", "")
            if not text or not text.startswith(stem) or len(text) > max_length:
                continue
            score = 0.0
            for tag in entry.get("tags", []):
                if tag.startswith("f:"):
                    try:
                        score = float(tag[2:])
                    except ValueError:
                        pass
            candidates.append((score, text))

        candidates.sort(key=lambda pair: pair[0], reverse=True)
        ordered = [text for _, text in candidates if text != word]

        result = [word] + ordered
        # Deduplicate while preserving order.
        seen: set[str] = set()
        deduped = [w for w in result if not (w in seen or seen.add(w))]
        return deduped[:_MAX_RESULTS]
