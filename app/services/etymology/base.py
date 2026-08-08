"""Etymology provider abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.services.dtos.etymology_data import EtymologyData


class EtymologyProvider(ABC):
    """Abstract base for any word-origin data source."""

    @abstractmethod
    async def fetch(self, word: str) -> EtymologyData:
        """Return etymology info for `word`, or `EtymologyData.unavailable()`.

        Must never raise for "not found" — that's a legitimate, expected
        outcome for many words and is represented by `is_available=False`,
        not an exception. Only transport-level failures should raise.
        """
        raise NotImplementedError

    def is_configured(self) -> bool:
        return True
