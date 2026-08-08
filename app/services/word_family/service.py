"""Word-family service — fallback chain across word-family providers."""

from __future__ import annotations

import logging

from app.core.config import Settings
from app.core.exceptions import ProviderError
from app.services.word_family.base import WordFamilyProvider
from app.services.word_family.datamuse import DatamuseWordFamilyProvider

logger = logging.getLogger(__name__)


class WordFamilyService:
    def __init__(self, providers: list[WordFamilyProvider]) -> None:
        self._providers = providers

    @classmethod
    def from_settings(cls, settings: Settings) -> "WordFamilyService":
        return cls([DatamuseWordFamilyProvider(timeout=settings.http_timeout_seconds)])

    async def fetch(self, word: str) -> list[str]:
        for provider in self._providers:
            if not provider.is_configured():
                continue
            try:
                result = await provider.fetch(word)
                if result:
                    return result
            except ProviderError:
                logger.warning("Word-family provider failed for '%s'", word, exc_info=True)
                continue
            except Exception:  # noqa: BLE001
                logger.warning("Unexpected word-family provider error for '%s'", word, exc_info=True)
                continue
        return []
