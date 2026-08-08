"""
Regression tests for `WordService.refresh_word()` and CSV auto-sync.

The `test_refresh_word_returns_populated_senses` test guards against a
real bug found during manual testing: `word.senses.clear()` lazy-loads
and marks the `senses` collection "loaded" on the Session, so a later
`selectinload` reload in the same Session silently skipped re-populating
it, leaving `refresh_word()` returning a word with an empty `senses`
list even though new rows existed in the database.
"""

from __future__ import annotations

import asyncio
import csv

import pytest

from app.core.constants import DictionarySource, PartOfSpeech
from app.services.dtos.etymology_data import EtymologyData
from app.services.dtos.word_data import SenseData, WordData
from app.services.io.csv_sync_service import CsvSyncService
from app.services.word_service import WordService


class _CountingProviderRegistry:
    def __init__(self) -> None:
        self.call_count = 0

    async def fetch(self, word: str) -> WordData:
        self.call_count += 1
        return WordData(
            headword=word,
            display_form=word,
            ipa=f"/v{self.call_count}/",
            senses=[SenseData(
                part_of_speech=PartOfSpeech.NOUN,
                definition_en=f"definition v{self.call_count}",
                synonyms=["syn"],
            )],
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


class _NoopMediaService:
    async def download_if_needed(self, *args, **kwargs):
        return None

    async def fetch_if_needed(self, *args, **kwargs):
        return None


@pytest.fixture
def rig(uow_factory, tmp_path):
    registry = _CountingProviderRegistry()
    csv_service = CsvSyncService(tmp_path / "vocabulary.csv")
    service = WordService(
        uow_factory,
        registry,
        _FakeTranslationService(),
        _NoopMediaService(),
        _NoopMediaService(),
        _FakeEtymologyService(),
        _FakeWordFamilyService(),
        csv_service,
    )
    return service, registry, csv_service


def test_duplicate_add_does_not_refetch_or_duplicate_row(rig):
    service, registry, csv_service = rig
    w1 = asyncio.run(service.add_word("word"))
    w2 = asyncio.run(service.add_word("word"))

    assert w1.id == w2.id
    assert registry.call_count == 1
    assert csv_service.row_count() == 1


def test_refresh_word_returns_populated_senses(rig):
    service, registry, csv_service = rig
    w1 = asyncio.run(service.add_word("word"))
    asyncio.run(service.add_word("word"))  # cache hit, must not affect refresh below

    w3 = asyncio.run(service.refresh_word(w1.id))

    assert len(w3.senses) == 1, "senses must not be empty after refresh"
    assert w3.senses[0].definition_en == "definition v2"
    assert w3.senses[0].synonyms == ["syn"]


def test_refresh_word_updates_csv_row_in_place(rig):
    service, registry, csv_service = rig
    w1 = asyncio.run(service.add_word("word"))
    asyncio.run(service.refresh_word(w1.id))

    assert csv_service.row_count() == 1
    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert rows[0]["phonetic_ipa"] == "/v2/"


def test_refresh_word_preserves_favorite_status(rig):
    service, registry, csv_service = rig
    w1 = asyncio.run(service.add_word("word"))
    service.toggle_favorite(w1.id)

    w3 = asyncio.run(service.refresh_word(w1.id))
    assert w3.is_favorite is True
