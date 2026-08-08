"""
Automated tests for `CsvSyncService`, covering every scenario listed in
the "CSV TEST REQUIREMENT" spec: one row per word, rows preserved across
additions, Persian text integrity, UTF-8-SIG encoding, multi-meaning
preservation, word family/etymology preservation, example preservation,
and duplicate/update-in-place behavior.
"""

from __future__ import annotations

import csv
import json

import pytest

from app.core.constants import CEFRLevel, DictionarySource, LearningStatus, PartOfSpeech
from app.database.models.review import ReviewState
from app.database.models.sense import WordRelation, WordSense
from app.database.models.word import Word
from app.services.dtos.etymology_data import EtymologyData
from app.services.io.csv_sync_service import CSV_COLUMNS, CsvSyncService, word_to_csv_row


@pytest.fixture
def csv_service(tmp_path):
    return CsvSyncService(tmp_path / "vocabulary.csv")


def _make_word(uow, headword: str, *, with_second_sense: bool = False) -> Word:
    word = uow.words.add(Word(
        headword=headword,
        display_form=headword,
        ipa="/x/",
        cefr_level=CEFRLevel.B2,
        source=DictionarySource.FREE_DICTIONARY,
    ))
    word.persian_meaning_combined = "دقیق، موشکاف"
    word.word_family = ["one", "two", "three"]
    word.etymology_available = True
    word.etymology_origin = "Latin"
    word.etymology_notes = "From Latin example."

    sense = WordSense(
        word_id=word.id,
        part_of_speech=PartOfSpeech.ADJECTIVE,
        definition_en="First definition.",
        meaning_fa="معنی اول",
        example_en="First example.",
        example_fa="مثال اول.",
    )
    sense.relations.append(WordRelation(relation_type="synonym", related_text="thorough"))
    sense.relations.append(WordRelation(relation_type="antonym", related_text="careless"))
    word.senses.append(sense)

    if with_second_sense:
        sense2 = WordSense(
            word_id=word.id,
            part_of_speech=PartOfSpeech.VERB,
            definition_en="Second definition.",
            meaning_fa="معنی دوم",
        )
        word.senses.append(sense2)

    uow.reviews.add(ReviewState(word_id=word.id, status=LearningStatus.NEW))
    uow.words.session.flush()
    return uow.words.get_by_id_eager(word.id)


# --- 1 & 2: one word = one row, second word = second row --------------------


def test_adding_one_word_creates_one_row(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)
    assert csv_service.row_count() == 1


def test_adding_second_word_creates_second_row_and_preserves_first(uow_factory, csv_service):
    with uow_factory() as uow:
        w1 = _make_word(uow, "meticulous")
    csv_service.sync_word(w1)

    with uow_factory() as uow:
        w2 = _make_word(uow, "ephemeral")
    csv_service.sync_word(w2)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2
    assert rows[0]["word"] == "meticulous"
    assert rows[1]["word"] == "ephemeral"


# --- 3: existing rows remain unchanged when a third is added ----------------


def test_existing_rows_unchanged_when_third_word_added(uow_factory, csv_service):
    with uow_factory() as uow:
        w1 = _make_word(uow, "alpha")
    csv_service.sync_word(w1)
    with uow_factory() as uow:
        w2 = _make_word(uow, "beta")
    csv_service.sync_word(w2)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        before = list(csv.DictReader(fh))

    with uow_factory() as uow:
        w3 = _make_word(uow, "gamma")
    csv_service.sync_word(w3)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        after = list(csv.DictReader(fh))

    assert after[0] == before[0]
    assert after[1] == before[1]
    assert len(after) == 3


# --- 4 & 5: Persian text + UTF-8-SIG ----------------------------------------


def test_persian_text_round_trips_correctly(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert rows[0]["persian_meaning"] == "دقیق، موشکاف"
    assert "معنی اول" not in rows[0]["persian_meaning"]  # combined field used, not per-sense


def test_file_is_utf8_sig_encoded(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)

    raw_bytes = csv_service.csv_path.read_bytes()
    assert raw_bytes.startswith(b"\xef\xbb\xbf"), "file must start with a UTF-8 BOM"
    # Decoding as plain utf-8 (BOM included) must NOT produce mojibake
    # like "Ø³Ù„Ø§Ù…" for "سلام" — confirm round-trip integrity instead.
    text = raw_bytes.decode("utf-8-sig")
    assert "دقیق" in text


# --- 6: multiple meanings preserved ------------------------------------------


def test_multiple_meanings_preserved_as_numbered_list(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "charge", with_second_sense=True)
    csv_service.sync_word(word)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert "1. First definition." in rows[0]["english_definition"]
    assert "2. Second definition." in rows[0]["english_definition"]
    assert "1." in rows[0]["persian_meaning"] or rows[0]["persian_meaning"] == "دقیق، موشکاف"


# --- 7: word family preserved -----------------------------------------------


def test_word_family_preserved_as_json(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "create")
    csv_service.sync_word(word)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert json.loads(rows[0]["word_family"]) == ["one", "two", "three"]


# --- 8: etymology preserved --------------------------------------------------


def test_etymology_preserved(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "incredible")
    csv_service.sync_word(word)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert rows[0]["etymology"] == "From Latin example."
    assert rows[0]["etymology_origin"] == "Latin"


def test_etymology_unavailable_stored_explicitly(uow_factory, csv_service):
    with uow_factory() as uow:
        word = uow.words.add(Word(headword="plain", display_form="plain"))
        word.etymology_available = False
        uow.words.session.flush()
        word = uow.words.get_by_id_eager(word.id)
    csv_service.sync_word(word)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert rows[0]["etymology"] == "Etymology unavailable"


# --- 9 & 10: English + Persian examples preserved ----------------------------


def test_english_and_persian_examples_preserved(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert rows[0]["example_en"] == "First example."
    assert rows[0]["example_fa"] == "مثال اول."


# --- 11 & 12: duplicate handling / update-in-place ---------------------------


def test_syncing_same_headword_twice_does_not_duplicate_row(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)
    csv_service.sync_word(word)  # sync again, unchanged

    assert csv_service.row_count() == 1


def test_updating_word_updates_existing_row_not_append(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)

    with uow_factory() as uow:
        stored = uow.words.get_by_headword("meticulous")
        stored.ipa = "/updated/"
        uow.words.session.flush()
        updated = uow.words.get_by_id_eager(stored.id)
    csv_service.sync_word(updated)

    assert csv_service.row_count() == 1
    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert rows[0]["phonetic_ipa"] == "/updated/"


# --- Column completeness ------------------------------------------------------


def test_csv_row_has_exactly_the_24_required_columns():
    assert len(CSV_COLUMNS) == 24


def test_synonyms_and_antonyms_are_json_encoded(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)

    with csv_service.csv_path.open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert json.loads(rows[0]["synonyms"]) == ["thorough"]
    assert json.loads(rows[0]["antonyms"]) == ["careless"]


def test_atomic_write_leaves_no_tmp_file_behind(uow_factory, csv_service):
    with uow_factory() as uow:
        word = _make_word(uow, "meticulous")
    csv_service.sync_word(word)

    tmp_path = csv_service.csv_path.with_suffix(csv_service.csv_path.suffix + ".tmp")
    assert not tmp_path.exists()
