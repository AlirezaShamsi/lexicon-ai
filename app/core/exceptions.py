"""
Custom exception hierarchy for Lexicon AI.

Using typed, specific exceptions (instead of bare `Exception`) allows the
UI layer to catch precisely what it can recover from and show the user a
meaningful, localized message rather than a raw stack trace.

Hierarchy
---------
LexiconError                       (base for everything the app raises)
├── ConfigurationError             missing/invalid settings
├── DatabaseError
│   ├── RecordNotFoundError
│   └── DatabaseCorruptionError
├── NetworkError
│   ├── NoInternetConnectionError
│   ├── APITimeoutError
│   └── RateLimitExceededError
├── ProviderError
│   ├── WordNotFoundError          every provider returned "not found"
│   └── AllProvidersFailedError    every provider raised an error
├── TranslationError
├── MediaError
│   ├── AudioDownloadError
│   └── ImageDownloadError
└── ImportExportError
"""

from __future__ import annotations


class LexiconError(Exception):
    """Base class for all application-specific exceptions."""

    def __init__(self, message: str, *, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.__cause__ = cause


# --- Configuration ------------------------------------------------------------


class ConfigurationError(LexiconError):
    """Raised when required configuration is missing or invalid."""


# --- Database -------------------------------------------------------------


class DatabaseError(LexiconError):
    """Base class for persistence-layer failures."""


class RecordNotFoundError(DatabaseError):
    """Raised when a lookup by id/word does not match any row."""


class DatabaseCorruptionError(DatabaseError):
    """Raised when the SQLite file fails integrity checks."""


# --- Networking -------------------------------------------------------------


class NetworkError(LexiconError):
    """Base class for network-related failures."""


class NoInternetConnectionError(NetworkError):
    """Raised when the device appears to be offline."""


class APITimeoutError(NetworkError):
    """Raised when a remote call exceeds the configured timeout."""


class RateLimitExceededError(NetworkError):
    """Raised when a provider responds with HTTP 429 / quota errors."""


# --- Dictionary providers ------------------------------------------------------


class ProviderError(LexiconError):
    """Base class for dictionary/translation/image provider failures."""


class WordNotFoundError(ProviderError):
    """Raised when a provider explicitly reports the word does not exist."""


class AllProvidersFailedError(ProviderError):
    """Raised when every configured provider failed for a given word."""

    def __init__(self, word: str, errors: dict[str, str]) -> None:
        self.word = word
        self.errors = errors
        details = "; ".join(f"{name}: {msg}" for name, msg in errors.items())
        super().__init__(f"All providers failed for '{word}': {details}")


# --- Translation -------------------------------------------------------------


class TranslationError(LexiconError):
    """Raised when Persian translation could not be produced."""


# --- Media (audio / images) --------------------------------------------------


class MediaError(LexiconError):
    """Base class for local media handling errors."""


class AudioDownloadError(MediaError):
    """Raised when pronunciation audio could not be fetched or saved."""


class ImageDownloadError(MediaError):
    """Raised when a representative image could not be fetched or saved."""


# --- Import / Export ----------------------------------------------------------


class ImportExportError(LexiconError):
    """Raised for CSV/Excel import, export, backup, or restore failures."""
