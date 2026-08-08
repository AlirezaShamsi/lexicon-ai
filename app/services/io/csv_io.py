"""CSV import/export service."""

from __future__ import annotations

import csv
import logging
from pathlib import Path

from app.core.exceptions import ImportExportError
from app.database.unit_of_work import UnitOfWorkFactory
from app.services.word_service import WordService

logger = logging.getLogger(__name__)

_COLUMNS = [
    "headword", "ipa", "part_of_speech", "definition_en", "meaning_fa",
    "example_en", "example_fa", "synonyms", "antonyms", "cefr_level",
    "source", "category", "is_favorite", "date_added",
]


class CsvIoService:
    def __init__(self, uow_factory: UnitOfWorkFactory, word_service: WordService) -> None:
        self._uow_factory = uow_factory
        self._word_service = word_service

    def export_csv(self, path: Path) -> int:
        """Write every word (one row per sense) to `path`. Returns row count."""
        try:
            with self._uow_factory() as uow:
                words = uow.words.list_all()
                rows = []
                for word in words:
                    senses = word.senses or [None]
                    for sense in senses:
                        rows.append({
                            "headword": word.display_form,
                            "ipa": word.ipa or "",
                            "part_of_speech": sense.part_of_speech.value if sense else "",
                            "definition_en": sense.definition_en if sense else "",
                            "meaning_fa": sense.meaning_fa if sense else "",
                            "example_en": sense.example_en if sense else "",
                            "example_fa": sense.example_fa if sense else "",
                            "synonyms": "; ".join(sense.synonyms) if sense else "",
                            "antonyms": "; ".join(sense.antonyms) if sense else "",
                            "cefr_level": word.cefr_level.value,
                            "source": word.source.value,
                            "category": word.category.name if word.category else "",
                            "is_favorite": word.is_favorite,
                            "date_added": word.date_added.isoformat(),
                        })

            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("w", newline="", encoding="utf-8-sig") as fh:
                writer = csv.DictWriter(fh, fieldnames=_COLUMNS)
                writer.writeheader()
                writer.writerows(rows)
            return len(rows)
        except OSError as exc:
            raise ImportExportError(f"Could not write CSV to {path}", cause=exc) from exc

    async def import_csv(self, path: Path) -> tuple[int, list[str]]:
        """Import headwords from a CSV's `headword` column via WordService.

        Returns (imported_count, list_of_errors). Any richer per-row data
        in the CSV besides `headword` is ignored — imported words are
        always re-fetched/normalized through the provider pipeline so
        their structure stays consistent with words added manually.
        """
        if not path.exists():
            raise ImportExportError(f"File not found: {path}")

        errors: list[str] = []
        imported = 0
        try:
            with path.open(newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh)
                if "headword" not in (reader.fieldnames or []):
                    raise ImportExportError("CSV must contain a 'headword' column")
                seen: set[str] = set()
                for row in reader:
                    headword = (row.get("headword") or "").strip()
                    if not headword or headword.lower() in seen:
                        continue
                    seen.add(headword.lower())
                    try:
                        await self._word_service.add_word(headword)
                        imported += 1
                    except Exception as exc:  # noqa: BLE001
                        errors.append(f"{headword}: {exc}")
        except OSError as exc:
            raise ImportExportError(f"Could not read CSV from {path}", cause=exc) from exc

        return imported, errors
