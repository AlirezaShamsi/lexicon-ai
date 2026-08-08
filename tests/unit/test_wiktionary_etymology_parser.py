"""
Unit tests for the Wiktionary etymology wikitext parser.

Fixture wikitext below is synthetic, written to mirror the real
MediaWiki markup format (affix templates, wikilinks, headings) — not
copied from any actual Wiktionary page — so these tests validate the
*parsing logic* without reproducing copyrighted content.
"""

from __future__ import annotations

from app.services.etymology.wiktionary import WiktionaryEtymologyProvider

SAMPLE_WIKITEXT_WITH_AFFIX = (
    "==Etymology==\n"
    "From {{affix|en|in-|cred|ible|t2=to believe}}, from Latin ''credibilis'', "
    "itself from [[credere|credere]] (\"to believe\").\n"
)

SAMPLE_WIKITEXT_PLAIN_PROSE = (
    "==Etymology==\n"
    "From Old French ''creacion'', from Latin ''creationem''.\n"
)

SAMPLE_WIKITEXT_EMPTY = "==Etymology==\n\n"


def _provider() -> WiktionaryEtymologyProvider:
    return WiktionaryEtymologyProvider()


def test_extracts_prefix_root_suffix_from_affix_template():
    result = _provider()._parse(SAMPLE_WIKITEXT_WITH_AFFIX)
    assert result.is_available is True
    assert result.prefix == "in-"
    assert result.suffix == "ible"
    assert result.root == "cred"


def test_detects_origin_language_from_prose():
    result = _provider()._parse(SAMPLE_WIKITEXT_WITH_AFFIX)
    assert result.origin == "Latin"


def test_cleans_wikilinks_to_display_text():
    result = _provider()._parse(SAMPLE_WIKITEXT_WITH_AFFIX)
    assert "[[" not in result.historical_development
    assert "]]" not in result.historical_development
    assert "credere" in result.historical_development


def test_plain_prose_without_affix_template_has_no_prefix_root_suffix():
    result = _provider()._parse(SAMPLE_WIKITEXT_PLAIN_PROSE)
    assert result.is_available is True
    assert result.prefix is None
    assert result.root is None
    assert result.origin in ("Latin", "Old French")  # first match wins; both present


def test_empty_section_returns_unavailable():
    result = _provider()._parse(SAMPLE_WIKITEXT_EMPTY)
    assert result.is_available is False


def test_unavailable_display_text_is_explicit():
    from app.services.dtos.etymology_data import EtymologyData

    unavailable = EtymologyData.unavailable()
    assert unavailable.as_display_text() == "Etymology unavailable"


def test_source_is_always_wiktionary_when_available():
    result = _provider()._parse(SAMPLE_WIKITEXT_WITH_AFFIX)
    assert result.source == "Wiktionary"
