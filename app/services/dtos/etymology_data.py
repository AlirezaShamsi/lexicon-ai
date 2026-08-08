"""DTO for word-origin (etymology) information."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class EtymologyData:
    """Normalized etymology info. Every field is honest-or-empty — never guessed.

    `origin`, `root`, `prefix`, `suffix`, `root_meaning` are only populated
    when the source material *literally* encodes them (e.g. a Wiktionary
    `{{affix|en|...}}` template, or an explicit "From Latin ..." sentence).
    `historical_development` carries the free-text etymology paragraph as
    published by the source, lightly cleaned of wiki markup — never
    paraphrased or invented. `is_available` is False when no provider
    returned anything usable; the UI/CSV then show "Etymology unavailable"
    rather than an empty-looking field.
    """

    is_available: bool = False
    origin: str | None = None
    prefix: str | None = None
    root: str | None = None
    suffix: str | None = None
    root_meaning: str | None = None
    historical_development: str | None = None
    source: str | None = None

    @classmethod
    def unavailable(cls) -> "EtymologyData":
        return cls(is_available=False)

    def as_display_text(self) -> str:
        if not self.is_available:
            return "Etymology unavailable"
        return self.historical_development or "Etymology unavailable"
