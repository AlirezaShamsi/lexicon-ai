"""
Typed application settings.

Uses pydantic-settings so every configuration value is validated once at
startup (fail fast) instead of raising cryptic `KeyError`s deep inside a
provider at runtime. All external credentials are optional here by design:
absence of a key simply removes that provider from the fallback chain
(see app/services/providers/registry.py) rather than crashing the app.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration, sourced from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Application ---------------------------------------------------
    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # --- Free Dictionary API ---------------------------------------------------
    free_dictionary_base_url: str = Field(
        default="https://api.dictionaryapi.dev/api/v2/entries/en",
        alias="FREE_DICTIONARY_BASE_URL",
    )

    # --- Oxford ---------------------------------------------------------------
    oxford_app_id: str | None = Field(default=None, alias="OXFORD_APP_ID")
    oxford_app_key: str | None = Field(default=None, alias="OXFORD_APP_KEY")
    oxford_base_url: str = Field(
        default="https://od-api.oxforddictionaries.com/api/v2",
        alias="OXFORD_BASE_URL",
    )

    # --- Merriam-Webster --------------------------------------------------------
    merriam_webster_api_key: str | None = Field(default=None, alias="MERRIAM_WEBSTER_API_KEY")
    merriam_webster_base_url: str = Field(
        default="https://www.dictionaryapi.com/api/v3/references/collegiate/json",
        alias="MERRIAM_WEBSTER_BASE_URL",
    )

    # --- Translation ------------------------------------------------------------
    translation_provider: str = Field(default="google", alias="TRANSLATION_PROVIDER")
    google_translate_api_key: str | None = Field(default=None, alias="GOOGLE_TRANSLATE_API_KEY")
    deepl_api_key: str | None = Field(default=None, alias="DEEPL_API_KEY")
    libretranslate_base_url: str = Field(
        default="https://libretranslate.com", alias="LIBRETRANSLATE_BASE_URL"
    )
    mymemory_contact_email: str | None = Field(default=None, alias="MYMEMORY_CONTACT_EMAIL")

    # --- Images -----------------------------------------------------------------
    unsplash_access_key: str | None = Field(default=None, alias="UNSPLASH_ACCESS_KEY")
    pexels_api_key: str | None = Field(default=None, alias="PEXELS_API_KEY")

    # --- Networking ---------------------------------------------------------
    http_timeout_seconds: float = Field(default=10.0, alias="HTTP_TIMEOUT_SECONDS")
    http_max_retries: int = Field(default=3, alias="HTTP_MAX_RETRIES")

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def oxford_enabled(self) -> bool:
        return bool(self.oxford_app_id and self.oxford_app_key)

    @property
    def merriam_webster_enabled(self) -> bool:
        return bool(self.merriam_webster_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached, process-wide `Settings` instance.

    Cached via `lru_cache` so the .env file is parsed exactly once; tests
    can call `get_settings.cache_clear()` to force a reload after mutating
    environment variables.
    """
    return Settings()
