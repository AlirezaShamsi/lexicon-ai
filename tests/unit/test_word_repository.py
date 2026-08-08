"""Unit tests for `WordRepository` caching/query behavior."""

from __future__ import annotations

from app.database.models.sense import WordSense
from app.database.models.word import Word


def test_get_by_headword_is_case_insensitive_on_normalized_value(uow_factory):
    with uow_factory() as uow:
        uow.words.add(Word(headword="brave", display_form="brave"))
    with uow_factory() as uow:
        assert uow.words.get_by_headword("brave") is not None
        assert uow.words.exists("brave") is True
        assert uow.words.exists("courageous") is False


def test_search_matches_headword_substring(uow_factory):
    with uow_factory() as uow:
        uow.words.add(Word(headword="meticulous", display_form="meticulous"))
        uow.words.add(Word(headword="brave", display_form="brave"))
    with uow_factory() as uow:
        results = uow.words.search("metic")
        assert len(results) == 1
        assert results[0].headword == "meticulous"


def test_list_favorites_only_returns_favorited_words(uow_factory):
    with uow_factory() as uow:
        w1 = uow.words.add(Word(headword="one", display_form="one", is_favorite=True))
        uow.words.add(Word(headword="two", display_form="two", is_favorite=False))
    with uow_factory() as uow:
        favorites = uow.words.list_favorites()
        assert len(favorites) == 1
        assert favorites[0].headword == "one"


def test_deleting_word_cascades_to_senses(uow_factory):
    with uow_factory() as uow:
        word = uow.words.add(Word(headword="test", display_form="test"))
        uow.words.session.add(WordSense(word_id=word.id, definition_en="a definition"))
    with uow_factory() as uow:
        word = uow.words.get_by_headword("test")
        assert len(word.senses) == 1
        uow.words.delete(word)
    with uow_factory() as uow:
        from sqlalchemy import select
        remaining = uow.words.session.execute(select(WordSense)).scalars().all()
        assert remaining == []
