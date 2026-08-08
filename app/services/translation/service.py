"""
Translation service — orchestrates provider fallback for EN->FA text.

Used by the word service whenever a dictionary provider did not supply
a Persian meaning/example itself (Free Dictionary API never does;
Oxford/M-W typically don't either), so in practice this runs for almost
every fetched word.
"""

from __future__ import annotations

import logging

from app.core.config import Settings
from app.core.exceptions import TranslationError
from app.services.translation.base import TranslationProvider
from app.services.translation.google_translate import GoogleTranslateProvider
from app.services.translation.google_translate_free import GoogleTranslateFreeProvider
from app.services.translation.libretranslate import LibreTranslateProvider
from app.services.translation.mymemory import MyMemoryProvider

logger = logging.getLogger(__name__)


class TranslationService:
    def __init__(self, providers: list[TranslationProvider]) -> None:
        self._providers = providers

    @classmethod
    def from_settings(cls, settings: Settings) -> "TranslationService":
        # Order matters: the official, keyed Google Cloud API (most
        # reliable, but requires the person to set up billing) goes
        # first if configured. Then two independent, genuinely free,
        # keyless services that need no setup at all. LibreTranslate's
        # public instance goes last — in practice it now frequently
        # rejects anonymous requests (400/429; see `LibreTranslateProvider`),
        # so it's kept only as a last-resort attempt rather than relied on.
        providers: list[TranslationProvider] = [
            GoogleTranslateProvider(settings.google_translate_api_key, timeout=settings.http_timeout_seconds),
            GoogleTranslateFreeProvider(timeout=settings.http_timeout_seconds),
            MyMemoryProvider(timeout=settings.http_timeout_seconds, contact_email=settings.mymemory_contact_email),
            LibreTranslateProvider(settings.libretranslate_base_url, timeout=settings.http_timeout_seconds),
        ]
        return cls(providers)

    async def translate(self, text: str) -> str | None:
        """Return a Persian translation, or None if every backend failed.

        Translation is treated as best-effort and non-fatal: a word is
        still saved without a Persian meaning rather than blocking the
        whole "add word" flow.
        """
        if not text.strip():
            return None
        for provider in self._providers:
            if not provider.is_configured():
                continue
            try:
                return await provider.translate(text)
            except TranslationError:
                logger.warning("Translation provider failed, trying next", exc_info=True)
                continue
        logger.warning("All translation providers failed or unconfigured for: %s", text[:50])
        return None
