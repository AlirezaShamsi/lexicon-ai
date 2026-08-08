"""
Application-wide constants and enumerations.

Centralizing these values avoids "magic strings" scattered across the
codebase and gives every layer (database, services, UI) a single source
of truth for shared vocabulary.
"""

from __future__ import annotations

from enum import Enum


class AppMeta:
    """Static application metadata."""

    NAME: str = "Lexicon AI"
    ORG_NAME: str = "LexiconAI"
    VERSION: str = "0.1.0"
    DB_FILENAME: str = "lexicon.db"
    AUTHOR: str = "Alireza Shamsi"
    AUTHOR_GITHUB_URL: str = "https://github.com/AlirezaShamsi"
    REPO_URL: str = "https://github.com/AlirezaShamsi/lexicon-ai"


class PartOfSpeech(str, Enum):
    """Standardized part-of-speech tags used across providers."""

    NOUN = "noun"
    VERB = "verb"
    ADJECTIVE = "adjective"
    ADVERB = "adverb"
    PRONOUN = "pronoun"
    PREPOSITION = "preposition"
    CONJUNCTION = "conjunction"
    INTERJECTION = "interjection"
    DETERMINER = "determiner"
    UNKNOWN = "unknown"


class CEFRLevel(str, Enum):
    """Common European Framework of Reference levels."""

    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"
    C1 = "C1"
    C2 = "C2"
    UNKNOWN = "unknown"


class AccentType(str, Enum):
    """Pronunciation accent variants."""

    UK = "uk"
    US = "us"


class ReviewGrade(str, Enum):
    """User self-assessment grade during spaced-repetition review.

    These map to the classic SM-2 quality buckets, simplified to the
    four-button UX popularized by modern SRS apps (Anki-style).
    """

    AGAIN = "again"
    HARD = "hard"
    GOOD = "good"
    EASY = "easy"


class LearningStatus(str, Enum):
    """Lifecycle status of a word in the learner's collection."""

    NEW = "new"
    LEARNING = "learning"
    REVIEWING = "reviewing"
    MASTERED = "mastered"


class DictionarySource(str, Enum):
    """Identifies which external provider supplied a piece of data.

    Stored per-word (and potentially per-field) so the UI can show
    provenance and so re-fetch/repair logic knows what was already tried.
    """

    FREE_DICTIONARY = "free_dictionary_api"
    OXFORD = "oxford"
    CAMBRIDGE = "cambridge"
    MERRIAM_WEBSTER = "merriam_webster"
    MANUAL = "manual"
    CACHE = "cache"


class TranslationProvider(str, Enum):
    """Identifies which translation backend produced Persian text."""

    GOOGLE = "google"
    DEEPL = "deepl"
    LIBRETRANSLATE = "libretranslate"
    NONE = "none"


class QuizType(str, Enum):
    """Supported quiz question formats."""

    MULTIPLE_CHOICE = "multiple_choice"
    FILL_IN_BLANK = "fill_in_blank"
    TYPING = "typing"
    MEANING_MATCH = "meaning_match"
    SYNONYM_MATCH = "synonym_match"
    ANTONYM_MATCH = "antonym_match"


# Directory names created under the user's application-data directory.
SUBDIR_IMAGES = "images"
SUBDIR_AUDIO = "audio"
SUBDIR_BACKUPS = "backups"
SUBDIR_LOGS = "logs"
SUBDIR_EXPORTS = "exports"
