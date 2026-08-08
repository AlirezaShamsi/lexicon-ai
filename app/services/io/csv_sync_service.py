"""
Automatic CSV synchronization service.

Unlike `CsvIoService` (manual "Export CSV" button — a full, on-demand
snapshot), this service keeps ONE persistent file, `data/vocabulary.csv`,
continuously in sync with SQLite: every successful `add_word()` appends
exactly one new row, and refreshing an existing word updates its row in
place rather than duplicating it. No user action is required.

Guarantees
----------
* One word = one row (never per-sense — multi-sense fields are combined
  into single, numbered cells, e.g. `persian_meaning`: "1. ... 2. ...").
* Exactly the 24 required columns, in the required order.
* UTF-8 with BOM (`utf-8-sig`) so Persian text renders correctly when
  the file is opened directly in Excel on Windows.
* Atomic writes: the full updated table is written to a `.tmp` file and
  only then swapped into place via `os.replace`, so a crash mid-write
  can never leave `vocabulary.csv` truncated or corrupted.
* CSV failures are logged and surfaced to the caller (so the UI can
  notify the user) but never roll back or delete the SQLite record —
  SQLite remains the source of truth; the CSV is a synchronized export.
"""

from __future__ import annotations

import csv
import json
import logging
import os
from pathlib import Path

from app.core.exceptions import ImportExportError
from app.database.models.word import Word

logger = logging.getLogger(__name__)

CSV_COLUMNS = [
    "word", "phonetic_ipa", "pronunciation_uk", "pronunciation_us",
    "part_of_speech", "english_definition", "persian_meaning",
    "persian_explanation", "example_en", "example_fa", "synonyms",
    "antonyms", "word_family", "etymology", "etymology_origin",
    "etymology_root", "etymology_prefix", "etymology_suffix",
    "cefr_level", "word_frequency", "source", "date_added",
    "favorite", "review_status",
]


def word_to_csv_row(word: Word) -> dict[str, str]:
    """Combine a (possibly multi-sense) `Word` into one flat CSV row.

    Multi-valued fields (definitions, Persian meanings, examples, part
    of speech) are numbered and joined so nothing is discarded, per the
    "preserve all meanings" requirement. List-shaped fields (synonyms,
    antonyms, word family) are JSON-encoded for easy downstream parsing.
    """
    senses = word.senses or []

    def _numbered(values: list[str]) -> str:
        cleaned = [v for v in values if v]
        if not cleaned:
            return ""
        if len(cleaned) == 1:
            return cleaned[0]
        return " ".join(f"{i}. {v}" for i, v in enumerate(cleaned, start=1))

    pos_list = list(dict.fromkeys(s.part_of_speech.value for s in senses))
    definitions = [s.definition_en for s in senses]
    meanings_fa = [s.meaning_fa for s in senses if s.meaning_fa]
    examples_en = [s.example_en for s in senses if s.example_en]
    examples_fa = [s.example_fa for s in senses if s.example_fa]

    all_synonyms: list[str] = []
    all_antonyms: list[str] = []
    for sense in senses:
        all_synonyms.extend(sense.synonyms)
        all_antonyms.extend(sense.antonyms)
    all_synonyms = list(dict.fromkeys(all_synonyms))
    all_antonyms = list(dict.fromkeys(all_antonyms))

    review_status = word.review_state.status.value if word.review_state else "new"

    return {
        "word": word.display_form,
        "phonetic_ipa": word.ipa or "",
        "pronunciation_uk": word.audio_uk_path or word.audio_uk_url or "",
        "pronunciation_us": word.audio_us_path or word.audio_us_url or "",
        "part_of_speech": "; ".join(pos_list),
        "english_definition": _numbered(definitions),
        "persian_meaning": word.persian_meaning_combined or _numbered(meanings_fa),
        "persian_explanation": word.persian_explanation or "",
        "example_en": _numbered(examples_en),
        "example_fa": _numbered(examples_fa),
        "synonyms": json.dumps(all_synonyms, ensure_ascii=False),
        "antonyms": json.dumps(all_antonyms, ensure_ascii=False),
        "word_family": json.dumps(word.word_family, ensure_ascii=False),
        "etymology": word.etymology_notes if word.etymology_available else "Etymology unavailable",
        "etymology_origin": word.etymology_origin or "",
        "etymology_root": word.etymology_root or "",
        "etymology_prefix": word.etymology_prefix or "",
        "etymology_suffix": word.etymology_suffix or "",
        "cefr_level": word.cefr_level.value,
        "word_frequency": "" if word.frequency_score is None else str(word.frequency_score),
        "source": word.source.value,
        "date_added": word.date_added.isoformat(),
        "favorite": "Yes" if word.is_favorite else "No",
        "review_status": review_status,
    }


class CsvSyncService:
    """Owns the single persistent `data/vocabulary.csv` file."""

    def __init__(self, csv_path: Path) -> None:
        self._csv_path = csv_path

    @property
    def csv_path(self) -> Path:
        return self._csv_path

    def _read_existing_rows(self) -> list[dict[str, str]]:
        if not self._csv_path.exists():
            return []
        try:
            with self._csv_path.open(newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh)
                return list(reader)
        except (OSError, csv.Error) as exc:
            logger.error("Could not read existing vocabulary.csv, treating as empty: %s", exc)
            return []

    def _write_rows_atomically(self, rows: list[dict[str, str]]) -> None:
        self._csv_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self._csv_path.with_suffix(self._csv_path.suffix + ".tmp")

        try:
            with tmp_path.open("w", newline="", encoding="utf-8-sig") as fh:
                writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                for row in rows:
                    writer.writerow({col: row.get(col, "") for col in CSV_COLUMNS})

            # Validate before swapping: re-read and check row count matches.
            with tmp_path.open(newline="", encoding="utf-8-sig") as fh:
                validated = list(csv.DictReader(fh))
            if len(validated) != len(rows):
                raise ImportExportError(
                    f"CSV validation failed: wrote {len(rows)} rows but read back {len(validated)}"
                )

            os.replace(tmp_path, self._csv_path)  # atomic on POSIX and Windows (same volume)
        except (OSError, csv.Error) as exc:
            tmp_path.unlink(missing_ok=True)
            raise ImportExportError(f"Could not write {self._csv_path}: {exc}", cause=exc) from exc

    def sync_word(self, word: Word) -> None:
        """Append `word` as a new row, or update its row in place if present.

        Never raises to a caller expecting the SQLite write to still be
        valid — callers should catch `ImportExportError` around this,
        log it, and notify the user, per the "don't delete the SQLite
        record on CSV failure" requirement. This method itself does not
        touch SQLite at all.
        """
        rows = self._read_existing_rows()
        new_row = word_to_csv_row(word)

        existing_index = next(
            (i for i, row in enumerate(rows) if row.get("word", "").strip().lower() == word.headword),
            None,
        )
        if existing_index is not None:
            rows[existing_index] = new_row
        else:
            rows.append(new_row)

        self._write_rows_atomically(rows)

    def remove_word(self, headword: str) -> None:
        rows = self._read_existing_rows()
        filtered = [r for r in rows if r.get("word", "").strip().lower() != headword.strip().lower()]
        if len(filtered) != len(rows):
            self._write_rows_atomically(filtered)

    def row_count(self) -> int:
        return len(self._read_existing_rows())
