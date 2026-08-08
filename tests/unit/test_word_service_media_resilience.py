"""
Regression test: media (audio/image) failures must never abort
`WordService.add_word()`.

This guards against a real bug found during manual testing — a UK audio
download timeout on a slow connection was propagating out of
`add_word()` and silently discarding an otherwise fully-fetched word
(definition, translation, synonyms all present). Per the spec, missing
audio/images must degrade gracefully, matching how translation failures
already behave.
"""

from __future__ import annotations

import asyncio
import pathlib

import pytest

from app.core.constants import DictionarySource, PartOfSpeech
from app.core.exceptions import AudioDownloadError, ImageDownloadError
from app.services.dtos.etymology_data import EtymologyData
from app.services.dtos.word_data import SenseData, WordData
from app.services.io.csv_sync_service import CsvSyncService
from app.services.word_service import WordService


class _FakeProviderRegistry:
    async def fetch(self, word: str) -> WordData:
        return WordData(
            headword=word,
            display_form=word,
            senses=[SenseData(part_of_speech=PartOfSpeech.NOUN, definition_en="a definition")],
            source=DictionarySource.MANUAL,
        )


class _FakeTranslationService:
    async def translate(self, text: str) -> None:
        return None


class _FakeEtymologyService:
    async def fetch(self, word: str) -> EtymologyData:
        return EtymologyData.unavailable()


class _FakeWordFamilyService:
    async def fetch(self, word: str) -> list[str]:
        return []


class _AlwaysFailingAudioService:
    async def download_if_needed(self, word: str, accent: str, url: str | None) -> str | None:
        raise AudioDownloadError(f"simulated timeout downloading {accent} audio for {word!r}")


class _AlwaysFailingImageService:
    async def fetch_if_needed(self, query: str | None) -> str | None:
        raise ImageDownloadError("simulated image download failure")


@pytest.fixture
def word_service(uow_factory, tmp_path: pathlib.Path) -> WordService:
    return WordService(
        uow_factory,
        _FakeProviderRegistry(),
        _FakeTranslationService(),
        _AlwaysFailingAudioService(),
        _AlwaysFailingImageService(),
        _FakeEtymologyService(),
        _FakeWordFamilyService(),
        CsvSyncService(tmp_path / "vocabulary.csv"),
    )


def test_add_word_succeeds_despite_audio_download_failure(word_service: WordService):
    word = asyncio.run(word_service.add_word("rue"))
    assert word.headword == "rue"
    assert word.audio_uk_path is None
    assert word.audio_us_path is None


def test_add_word_succeeds_despite_image_download_failure(word_service: WordService):
    word = asyncio.run(word_service.add_word("rue"))
    assert word.image_path is None


def test_word_is_actually_persisted_and_retrievable(word_service: WordService, uow_factory):
    asyncio.run(word_service.add_word("rue"))
    with uow_factory() as uow:
        stored = uow.words.get_by_headword("rue")
    assert stored is not None
    assert stored.senses[0].definition_en == "a definition"
