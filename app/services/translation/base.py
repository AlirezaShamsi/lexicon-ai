"""Translation provider abstraction (English -> Persian)."""

from __future__ import annotations

from abc import ABC, abstractmethod


class TranslationProvider(ABC):
    """Abstract base for any EN->FA translation backend."""

    @abstractmethod
    async def translate(self, text: str) -> str:
        """Translate `text` from English to natural, fluent Persian.

        Raises `TranslationError` if the backend is unavailable or the
        request fails.
        """
        raise NotImplementedError

    def is_configured(self) -> bool:
        return True
