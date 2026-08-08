"""Unit tests for the Datamuse word-family stem/filter/rank logic."""

from __future__ import annotations

from app.services.word_family.datamuse import DatamuseWordFamilyProvider, _guess_stem

SAMPLE_DATAMUSE_RESPONSE = [
    {"word": "create", "tags": ["f:120.5"]},
    {"word": "creates", "tags": ["f:15.2"]},
    {"word": "created", "tags": ["f:80.1"]},
    {"word": "creating", "tags": ["f:40.0"]},
    {"word": "creation", "tags": ["f:95.3"]},
    {"word": "creative", "tags": ["f:110.7"]},
    {"word": "creativity", "tags": ["f:60.0"]},
    {"word": "creator", "tags": ["f:70.0"]},
    {"word": "creationism", "tags": ["f:5.0"]},  # long tail, should be excluded by length cap
    {"word": "createlonglongword", "tags": ["f:1.0"]},  # way too long, excluded
]


def test_guess_stem_strips_common_suffixes():
    assert _guess_stem("creation") == "cre"  # "ation" stripped
    assert _guess_stem("running") == "runn"  # "ing" stripped
    assert _guess_stem("cats") == "cat"


def test_guess_stem_leaves_short_words_alone_to_avoid_over_stripping():
    # Stripping "s" from "as" would leave a 1-char stem below the minimum.
    assert _guess_stem("as") == "as"


def test_filter_and_rank_includes_original_word_first():
    provider = DatamuseWordFamilyProvider()
    result = provider._filter_and_rank("create", "creat", SAMPLE_DATAMUSE_RESPONSE)
    assert result[0] == "create"


def test_filter_and_rank_sorts_by_frequency_score_descending():
    provider = DatamuseWordFamilyProvider()
    result = provider._filter_and_rank("create", "creat", SAMPLE_DATAMUSE_RESPONSE)
    # "create" is forced first; after that, "creative" (110.7) should
    # outrank "creation" (95.3) which outranks "creator" (70.0).
    ranked_rest = result[1:]
    assert ranked_rest.index("creative") < ranked_rest.index("creation")
    assert ranked_rest.index("creation") < ranked_rest.index("creator")


def test_filter_and_rank_excludes_overly_long_matches():
    provider = DatamuseWordFamilyProvider()
    result = provider._filter_and_rank("create", "creat", SAMPLE_DATAMUSE_RESPONSE)
    assert "createlonglongword" not in result


def test_filter_and_rank_deduplicates():
    provider = DatamuseWordFamilyProvider()
    payload = SAMPLE_DATAMUSE_RESPONSE + [{"word": "create", "tags": ["f:999"]}]
    result = provider._filter_and_rank("create", "creat", payload)
    assert result.count("create") == 1


def test_filter_and_rank_caps_at_max_results():
    provider = DatamuseWordFamilyProvider()
    big_payload = [{"word": f"creat{i}", "tags": [f"f:{i}"]} for i in range(50)]
    result = provider._filter_and_rank("create", "creat", big_payload)
    assert len(result) <= 12
