"""Word-family provider abstraction."""

from __future__ import annotations

from abc import ABC, abstractmethod


class WordFamilyProvider(ABC):
    """Abstract base for a source of derivationally-related word forms."""

    @abstractmethod
    async def fetch(self, word: str) -> list[str]:
        """Return real, sourced related word forms for `word` (never invented).

        An empty list means "no reliable relations found" — a legitimate
        outcome, not an error. Only transport-level failures should raise.
        """
        raise NotImplementedError

    def is_configured(self) -> bool:
        return True
