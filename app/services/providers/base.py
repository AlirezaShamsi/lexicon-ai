"""
Dictionary provider abstraction.

Every online dictionary is wrapped behind this interface so the rest of
the app (and any future provider) never depends on a specific API's
response shape. Adding a new source means writing one class that
implements `DictionaryProvider` — nothing else in the codebase changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.core.constants import DictionarySource
from app.services.dtos.word_data import WordData


class DictionaryProvider(ABC):
    """Abstract base for any dictionary data source."""

    source: DictionarySource

    @abstractmethod
    async def fetch(self, word: str) -> WordData:
        """Fetch and normalize data for `word`.

        Raises
        ------
        WordNotFoundError
            The provider understood the request but has no entry.
        APITimeoutError / RateLimitExceededError / NetworkError
            Transport-level failure; the registry will try the next
            provider in the fallback chain.
        """
        raise NotImplementedError

    def is_configured(self) -> bool:
        """Whether this provider has the credentials it needs to run.

        Providers that need no key (e.g. Free Dictionary API) always
        return True. Keyed providers check `Settings` and return False
        when absent, so the registry silently skips them.
        """
        return True
