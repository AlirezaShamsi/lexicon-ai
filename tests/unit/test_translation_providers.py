"""
Unit tests for the new keyless translation providers and the fallback
order in `TranslationService`.

This is a direct regression test for a real production bug: the public
LibreTranslate.com instance now rejects anonymous requests (HTTP
400/429), so every word added went untranslated. `GoogleTranslateFreeProvider`
and `MyMemoryProvider` are keyless, genuinely free alternatives placed
ahead of LibreTranslate in the fallback chain.
"""

from __future__ import annotations

import asyncio

import pytest

from app.core.exceptions import TranslationError
from app.services.translation.google_translate_free import GoogleTranslateFreeProvider
from app.services.translation.mymemory import MyMemoryProvider
from app.services.translation.service import TranslationService

# --- GoogleTranslateFreeProvider ---------------------------------------------

SAMPLE_GOOGLE_FREE_RESPONSE = [
    [["دقیق، موشکاف", "meticulous", None, None, 1]],
    None,
    "en",
]

SAMPLE_GOOGLE_FREE_MULTI_SEGMENT_RESPONSE = [
    [
        ["اولین جمله. ", "First sentence. ", None, None, 1],
        ["جمله دوم.", "Second sentence.", None, None, 1],
    ],
    None,
    "en",
]


def test_google_free_parses_single_segment():
    result = GoogleTranslateFreeProvider._parse_response(
        SAMPLE_GOOGLE_FREE_RESPONSE, original_text="meticulous"
    )
    assert result == "دقیق، موشکاف"


def test_google_free_joins_multiple_segments():
    result = GoogleTranslateFreeProvider._parse_response(
        SAMPLE_GOOGLE_FREE_MULTI_SEGMENT_RESPONSE, original_text="First sentence. Second sentence."
    )
    assert result == "اولین جمله. جمله دوم."


def test_google_free_raises_on_malformed_response():
    with pytest.raises(TranslationError):
        GoogleTranslateFreeProvider._parse_response({"unexpected": "shape"}, original_text="x")


def test_google_free_raises_on_empty_translation():
    with pytest.raises(TranslationError):
        GoogleTranslateFreeProvider._parse_response([[], None, "en"], original_text="x")


# --- MyMemoryProvider ---------------------------------------------------------

SAMPLE_MYMEMORY_RESPONSE = {
    "responseData": {"translatedText": "دقیق، موشکاف", "match": 1.0},
    "responseStatus": 200,
    "matches": [],
}

SAMPLE_MYMEMORY_QUOTA_EXCEEDED_RESPONSE = {
    "responseData": {
        "translatedText": (
            "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS FOR TODAY"
        ),
        "match": 0,
    },
    "responseStatus": 200,
}

SAMPLE_MYMEMORY_ERROR_RESPONSE = {"responseData": {}, "responseStatus": 403}


def test_mymemory_parses_successful_response():
    result = MyMemoryProvider._parse_response(SAMPLE_MYMEMORY_RESPONSE, original_text="meticulous")
    assert result == "دقیق، موشکاف"


def test_mymemory_detects_quota_warning_disguised_as_success():
    with pytest.raises(TranslationError):
        MyMemoryProvider._parse_response(
            SAMPLE_MYMEMORY_QUOTA_EXCEEDED_RESPONSE, original_text="meticulous"
        )


def test_mymemory_raises_on_non_200_response_status():
    with pytest.raises(TranslationError):
        MyMemoryProvider._parse_response(SAMPLE_MYMEMORY_ERROR_RESPONSE, original_text="x")


# --- TranslationService fallback order ----------------------------------------


class _AlwaysFailingProvider:
    def __init__(self, name: str, calls: list[str]) -> None:
        self.name = name
        self.calls = calls

    def is_configured(self) -> bool:
        return True

    async def translate(self, text: str) -> str:
        self.calls.append(self.name)
        raise TranslationError(f"{self.name} always fails")


class _SucceedingProvider:
    def __init__(self, name: str, calls: list[str], result: str = "ترجمه") -> None:
        self.name = name
        self.calls = calls
        self.result = result

    def is_configured(self) -> bool:
        return True

    async def translate(self, text: str) -> str:
        self.calls.append(self.name)
        return self.result


def test_service_falls_through_to_next_provider_on_failure():
    calls: list[str] = []
    service = TranslationService([
        _AlwaysFailingProvider("first", calls),
        _SucceedingProvider("second", calls),
    ])
    result = asyncio.run(service.translate("hello"))
    assert result == "ترجمه"
    assert calls == ["first", "second"]


def test_service_returns_none_when_every_provider_fails():
    calls: list[str] = []
    service = TranslationService([
        _AlwaysFailingProvider("a", calls),
        _AlwaysFailingProvider("b", calls),
    ])
    result = asyncio.run(service.translate("hello"))
    assert result is None
    assert calls == ["a", "b"]


def test_service_never_calls_unconfigured_providers():
    calls: list[str] = []

    class _Unconfigured(_SucceedingProvider):
        def is_configured(self) -> bool:
            return False

    service = TranslationService([
        _Unconfigured("skip-me", calls),
        _SucceedingProvider("use-me", calls),
    ])
    result = asyncio.run(service.translate("hello"))
    assert result == "ترجمه"
    assert calls == ["use-me"]
