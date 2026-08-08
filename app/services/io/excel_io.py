"""Excel (.xlsx) export service, built on openpyxl."""

from __future__ import annotations

from pathlib import Path

from app.core.exceptions import ImportExportError
from app.database.unit_of_work import UnitOfWorkFactory

_HEADERS = [
    "Word", "IPA", "Part of Speech", "Definition (EN)", "Meaning (FA)",
    "Example (EN)", "Example (FA)", "Synonyms", "Antonyms", "CEFR",
    "Category", "Favorite", "Date Added",
]


class ExcelIoService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def export_excel(self, path: Path) -> int:
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill
        except ImportError as exc:  # pragma: no cover
            raise ImportExportError("openpyxl is required for Excel export") from exc

        with self._uow_factory() as uow:
            words = uow.words.list_all()

        wb = Workbook()
        ws = wb.active
        ws.title = "Vocabulary"
        ws.append(_HEADERS)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="4C6EF5")

        row_count = 0
        for word in words:
            senses = word.senses or [None]
            for sense in senses:
                ws.append([
                    word.display_form,
                    word.ipa or "",
                    sense.part_of_speech.value if sense else "",
                    sense.definition_en if sense else "",
                    sense.meaning_fa if sense else "",
                    sense.example_en if sense else "",
                    sense.example_fa if sense else "",
                    "; ".join(sense.synonyms) if sense else "",
                    "; ".join(sense.antonyms) if sense else "",
                    word.cefr_level.value,
                    word.category.name if word.category else "",
                    "Yes" if word.is_favorite else "No",
                    word.date_added.strftime("%Y-%m-%d"),
                ])
                row_count += 1

        for column_cells in ws.columns:
            length = max((len(str(c.value)) for c in column_cells if c.value), default=10)
            ws.column_dimensions[column_cells[0].column_letter].width = min(length + 2, 60)

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            wb.save(path)
        except OSError as exc:
            raise ImportExportError(f"Could not write Excel file to {path}", cause=exc) from exc

        return row_count
