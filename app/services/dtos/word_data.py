"""
Data Transfer Objects used between the provider layer and the word service.

These are plain, provider-agnostic dataclasses. No provider's raw JSON
shape ever leaks past `app/services/providers/*` — everything downstream
(translation, persistence, UI) works with these normalized structures.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.constants import CEFRLevel, DictionarySource, PartOfSpeech
from app.services.dtos.etymology_data import EtymologyData


@dataclass(slots=True)
class SenseData:
    """One normalized meaning of a word."""

    part_of_speech: PartOfSpeech
    definition_en: str
    example_en: str | None = None
    synonyms: list[str] = field(default_factory=list)
    antonyms: list[str] = field(default_factory=list)
    meaning_fa: str | None = None
    example_fa: str | None = None


@dataclass(slots=True)
class WordData:
    """Normalized, provider-agnostic representation of a fetched word."""

    headword: str
    display_form: str
    ipa: str | None = None
    audio_uk_url: str | None = None
    audio_us_url: str | None = None
    senses: list[SenseData] = field(default_factory=list)
    cefr_level: CEFRLevel = CEFRLevel.UNKNOWN
    frequency_score: float | None = None
    source: DictionarySource = DictionarySource.MANUAL
    image_query: str | None = None
    """A concrete-noun search phrase for the image provider, if applicable."""

    word_family: list[str] = field(default_factory=list)
    """Real, sourced related word forms (never invented). Empty if none found."""

    etymology: EtymologyData = field(default_factory=EtymologyData.unavailable)

    explanation_fa: str | None = None
    """A single richer Persian paragraph covering the word as a whole,
    distinct from each `SenseData.meaning_fa`."""
