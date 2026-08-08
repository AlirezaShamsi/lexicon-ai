"""Etymology service — fallback chain across etymology providers."""

from __future__ import annotations

import logging

from app.core.config import Settings
from app.core.exceptions import ProviderError
from app.services.dtos.etymology_data import EtymologyData
from app.services.etymology.base import EtymologyProvider
from app.services.etymology.wiktionary import WiktionaryEtymologyProvider

logger = logging.getLogger(__name__)


class EtymologyService:
    def __init__(self, providers: list[EtymologyProvider]) -> None:
        self._providers = providers

    @classmethod
    def from_settings(cls, settings: Settings) -> "EtymologyService":
        return cls([WiktionaryEtymologyProvider(timeout=settings.http_timeout_seconds)])

    async def fetch(self, word: str) -> EtymologyData:
        """Try each provider; return the first with real data.

        Never raises: a transport failure or "not found" both resolve to
        `EtymologyData.unavailable()`, per the "never silently fail the
        whole word" and "explicitly store Unavailable" requirements.
        """
        for provider in self._providers:
            if not provider.is_configured():
                continue
            try:
                result = await provider.fetch(word)
                if result.is_available:
                    return result
            except ProviderError:
                logger.warning("Etymology provider failed for '%s'", word, exc_info=True)
                continue
            except Exception:  # noqa: BLE001
                logger.warning("Unexpected etymology provider error for '%s'", word, exc_info=True)
                continue
        return EtymologyData.unavailable()
