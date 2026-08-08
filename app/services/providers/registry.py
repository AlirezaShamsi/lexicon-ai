"""
Provider registry — implements the "try each provider in order, fall
back automatically on failure" requirement.
"""

from __future__ import annotations

import logging

from app.core.config import Settings
from app.core.exceptions import AllProvidersFailedError, ProviderError, WordNotFoundError
from app.services.dtos.word_data import WordData
from app.services.providers.base import DictionaryProvider
from app.services.providers.free_dictionary import FreeDictionaryProvider
from app.services.providers.merriam_webster import MerriamWebsterProvider
from app.services.providers.oxford import OxfordProvider

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Holds an ordered chain of dictionary providers and fetches through it."""

    def __init__(self, providers: list[DictionaryProvider]) -> None:
        self._providers = providers

    @classmethod
    def from_settings(cls, settings: Settings) -> "ProviderRegistry":
        """Build the default fallback chain from application settings.

        Order: Free Dictionary API (always available) -> Oxford -> M-W.
        Unconfigured providers are still constructed but excluded from
        `fetch()` via `is_configured()`, keeping this a single place to
        add a future provider.
        """
        providers: list[DictionaryProvider] = [
            FreeDictionaryProvider(
                settings.free_dictionary_base_url, timeout=settings.http_timeout_seconds
            ),
            OxfordProvider(
                settings.oxford_app_id,
                settings.oxford_app_key,
                settings.oxford_base_url,
                timeout=settings.http_timeout_seconds,
            ),
            MerriamWebsterProvider(
                settings.merriam_webster_api_key,
                settings.merriam_webster_base_url,
                timeout=settings.http_timeout_seconds,
            ),
        ]
        return cls(providers)

    async def fetch(self, word: str) -> WordData:
        """Try every configured provider in order; return the first success.

        Raises
        ------
        WordNotFoundError
            Every provider explicitly reported "not found" (no data exists).
        AllProvidersFailedError
            Every provider raised a transport/other error (data may exist,
            but nothing was reachable) — distinguished so the UI can show
            "try again later" instead of "word doesn't exist".
        """
        errors: dict[str, str] = {}
        saw_not_found = False

        for provider in self._providers:
            if not provider.is_configured():
                continue
            try:
                logger.info("Fetching '%s' from %s", word, provider.source.value)
                return await provider.fetch(word)
            except WordNotFoundError:
                saw_not_found = True
                continue
            except ProviderError as exc:
                errors[provider.source.value] = str(exc)
                continue
            except Exception as exc:  # noqa: BLE001 - normalize unexpected errors
                logger.exception("Unexpected error from provider %s", provider.source.value)
                errors[provider.source.value] = str(exc)
                continue

        if saw_not_found and not errors:
            raise WordNotFoundError(f"'{word}' was not found in any dictionary source")
        raise AllProvidersFailedError(word, errors)
