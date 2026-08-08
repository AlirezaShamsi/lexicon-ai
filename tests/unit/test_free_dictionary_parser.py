"""Unit tests for the Free Dictionary API response parser."""

from __future__ import annotations

import pytest

from app.core.constants import PartOfSpeech
from app.core.exceptions import WordNotFoundError
from app.services.providers.free_dictionary import FreeDictionaryProvider

SAMPLE_PAYLOAD = [{
    "word": "meticulous",
    "phonetics": [{"text": "/mɪˈtɪkjələs/", "audio": "https://example.com/meticulous-uk.mp3"}],
    "meanings": [{
        "partOfSpeech": "adjective",
        "synonyms": ["thorough"],
        "antonyms": [],
        "definitions": [{
            "definition": "Showing great attention to detail; very careful and precise.",
            "example": "A meticulous craftsman.",
            "synonyms": [],
            "antonyms": ["careless"],
        }],
    }],
}]


@pytest.fixture
def provider() -> FreeDictionaryProvider:
    return FreeDictionaryProvider("https://api.dictionaryapi.dev/api/v2/entries/en")


def test_parses_headword_and_ipa(provider: FreeDictionaryProvider):
    data = provider._parse("meticulous", SAMPLE_PAYLOAD)
    assert data.headword == "meticulous"
    assert data.ipa == "/mɪˈtɪkjələs/"


def test_parses_audio_url(provider: FreeDictionaryProvider):
    data = provider._parse("meticulous", SAMPLE_PAYLOAD)
    assert data.audio_uk_url == "https://example.com/meticulous-uk.mp3"


def test_parses_sense_with_pos_definition_example(provider: FreeDictionaryProvider):
    data = provider._parse("meticulous", SAMPLE_PAYLOAD)
    assert len(data.senses) == 1
    sense = data.senses[0]
    assert sense.part_of_speech == PartOfSpeech.ADJECTIVE
    assert "attention to detail" in sense.definition_en
    assert sense.example_en == "A meticulous craftsman."


def test_synonyms_and_antonyms_fall_back_to_meaning_level(provider: FreeDictionaryProvider):
    data = provider._parse("meticulous", SAMPLE_PAYLOAD)
    sense = data.senses[0]
    assert sense.synonyms == ["thorough"]
    assert sense.antonyms == ["careless"]


def test_raises_word_not_found_for_empty_definitions(provider: FreeDictionaryProvider):
    payload = [{"word": "x", "phonetics": [], "meanings": []}]
    with pytest.raises(WordNotFoundError):
        provider._parse("x", payload)


def test_image_query_only_set_for_nouns(provider: FreeDictionaryProvider):
    verb_payload = [{
        "word": "run",
        "phonetics": [],
        "meanings": [{
            "partOfSpeech": "verb",
            "definitions": [{"definition": "To move fast on foot."}],
        }],
    }]
    data = provider._parse("run", verb_payload)
    assert data.image_query is None
