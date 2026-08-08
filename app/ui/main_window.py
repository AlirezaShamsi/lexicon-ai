"""
Main application window.

Two pages behind a top nav bar, reached via `QStackedWidget`:
  - Home: add-word box, search, and the word list + detail. The only
    two things a person needs on first open: add a word, or find one.
  - Dashboard: statistics, practice launch points, and library
    navigation (Favorites / Review Queue / Recently Added) — everything
    else, deliberately kept off the home screen.

This class is the "controller" that connects widget signals to services
from the DI `Container`, using `AsyncWorker` for anything that touches
the network so the UI thread never blocks.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import AppMeta, QuizType, ReviewGrade
from app.core.container import Container
from app.ui.dialogs.about_dialog import AboutDialog
from app.ui.dialogs.flashcard_dialog import FlashcardDialog
from app.ui.dialogs.quiz_dialog import QuizDialog
from app.ui.widgets.dashboard_page import DashboardPage
from app.ui.widgets.left_panel import LeftPanel
from app.ui.widgets.middle_panel import MiddlePanel
from app.ui.workers.async_worker import AsyncWorker

logger = logging.getLogger(__name__)

PAGE_HOME = 0
PAGE_DASHBOARD = 1

_FILTER_LABELS = {
    "all": "ALL WORDS",
    "favorites": "FAVORITES",
    "due": "REVIEW QUEUE",
    "recent": "RECENTLY ADDED",
}


class MainWindow(QMainWindow):
    def __init__(self, container: Container) -> None:
        super().__init__()
        self.container = container
        self.setWindowTitle(f"{AppMeta.NAME} — English Vocabulary Learning")
        self.resize(1280, 800)

        self._current_filter = "recent"
        self._active_worker: AsyncWorker | None = None
        self._media_player = QMediaPlayer(self)
        self._audio_output = QAudioOutput(self)
        self._media_player.setAudioOutput(self._audio_output)

        self._build_ui()
        self._build_menu()
        self._connect_signals()
        self.refresh_word_list()
        self.refresh_stats()

    # --- UI construction -----------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_nav_bar())

        self.stack = QStackedWidget()
        outer.addWidget(self.stack, stretch=1)

        # --- Home page: add + search + word list + word detail ---------
        home_page = QWidget()
        home_layout = QHBoxLayout(home_page)
        home_layout.setContentsMargins(12, 12, 12, 12)
        home_layout.setSpacing(12)

        self.left_panel = LeftPanel()
        self.middle_panel = MiddlePanel()
        home_layout.addWidget(self.left_panel, stretch=2)
        home_layout.addWidget(self.middle_panel, stretch=5)
        self.stack.addWidget(home_page)

        # --- Dashboard page: stats + practice + library filters --------
        self.dashboard_page = DashboardPage()
        self.stack.addWidget(self.dashboard_page)

        self.setCentralWidget(central)

    def _build_nav_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("NavBar")
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(8)

        from PySide6.QtWidgets import QLabel

        title = QLabel(AppMeta.NAME)
        title.setObjectName("HeaderLabel")
        layout.addWidget(title)

        credit = QLabel(f"by {AppMeta.AUTHOR}")
        credit.setObjectName("MutedLabel")
        credit.setCursor(Qt.CursorShape.PointingHandCursor)
        credit.setToolTip(AppMeta.AUTHOR_GITHUB_URL)
        credit.mousePressEvent = lambda _event: self._show_about_dialog()
        layout.addWidget(credit)

        layout.addStretch(1)

        self.home_nav_button = QPushButton("🏠  Home")
        self.home_nav_button.setCheckable(True)
        self.home_nav_button.setChecked(True)
        self.home_nav_button.clicked.connect(lambda: self._switch_page(PAGE_HOME))
        layout.addWidget(self.home_nav_button)

        self.dashboard_nav_button = QPushButton("📊  Dashboard")
        self.dashboard_nav_button.setCheckable(True)
        self.dashboard_nav_button.clicked.connect(lambda: self._switch_page(PAGE_DASHBOARD))
        layout.addWidget(self.dashboard_nav_button)

        return bar

    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.home_nav_button.setChecked(index == PAGE_HOME)
        self.dashboard_nav_button.setChecked(index == PAGE_DASHBOARD)
        if index == PAGE_DASHBOARD:
            self.refresh_stats()

    def _build_menu(self) -> None:
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("&File")
        file_menu.addAction(self._make_action("Import CSV…", self._import_csv))
        file_menu.addAction(self._make_action("Export CSV…", self._export_csv))
        file_menu.addAction(self._make_action("Export Excel…", self._export_excel))
        file_menu.addSeparator()
        file_menu.addAction(self._make_action("Backup Database…", self._backup_database))
        file_menu.addAction(self._make_action("Restore Database…", self._restore_database))
        file_menu.addSeparator()
        file_menu.addAction(self._make_action("Exit", self.close))

        practice_menu = menu_bar.addMenu("&Practice")
        practice_menu.addAction(self._make_action("Start Review Queue", self._start_review))
        practice_menu.addAction(self._make_action("Quiz Mode", self._start_quiz))
        practice_menu.addAction(self._make_action("Flashcard Mode", self._start_flashcards))

        help_menu = menu_bar.addMenu("&Help")
        help_menu.addAction(self._make_action(f"About {AppMeta.NAME}", self._show_about_dialog))

    def _make_action(self, text: str, handler) -> QAction:
        action = QAction(text, self)
        action.triggered.connect(handler)
        return action

    def _show_about_dialog(self) -> None:
        AboutDialog(self).exec()

    def _connect_signals(self) -> None:
        self.left_panel.add_word_requested.connect(self._on_add_word)
        self.left_panel.search_changed.connect(self._on_search_changed)
        self.left_panel.word_selected.connect(self._on_word_selected)

        self.middle_panel.play_uk_requested.connect(lambda wid: self._play_audio(wid, "uk"))
        self.middle_panel.play_us_requested.connect(lambda wid: self._play_audio(wid, "us"))
        self.middle_panel.favorite_toggled.connect(self._on_favorite_toggled)
        self.middle_panel.delete_requested.connect(self._on_delete_word)
        self.middle_panel.related_word_clicked.connect(self._on_related_word_clicked)

        self.dashboard_page.filter_selected.connect(self._on_filter_selected_from_dashboard)
        self.dashboard_page.quiz_requested.connect(self._start_quiz)
        self.dashboard_page.flashcards_requested.connect(self._start_flashcards)
        self.dashboard_page.review_requested.connect(self._start_review)

    # --- Word list / detail ---------------------------------------------------

    def refresh_word_list(self) -> None:
        service = self.container.word_service
        if self._current_filter == "favorites":
            words = service.list_favorites()
        elif self._current_filter == "due":
            words = self.container.srs_service.get_due_words()
        elif self._current_filter == "recent":
            words = service.list_recent()
        else:
            words = service.search("")
        self.left_panel.set_words(list(words), label=_FILTER_LABELS.get(self._current_filter))

    def refresh_stats(self) -> None:
        stats = self.container.stats_service.get_dashboard_stats()
        self.dashboard_page.update_stats(stats)

    def _on_search_changed(self, query: str) -> None:
        if not query.strip():
            self.refresh_word_list()
            return
        words = self.container.word_service.search(query)
        self.left_panel.set_words(list(words), label="SEARCH RESULTS")

    def _on_filter_selected_from_dashboard(self, key: str) -> None:
        """A library filter was picked on the Dashboard — apply it and jump Home."""
        self._current_filter = key
        self.refresh_word_list()
        self._switch_page(PAGE_HOME)

    def _on_word_selected(self, word_id: int) -> None:
        with self.container.uow_factory() as uow:
            word = uow.words.get_by_id_eager(word_id)
        if word:
            self.middle_panel.display_word(word)

    # --- Add word (async) ------------------------------------------------------

    def _on_add_word(self, word: str) -> None:
        """Add `word`, or — if it already exists — ask the user what to do.

        Per the duplicate-handling requirement: never silently create a
        duplicate row. Detecting the existing word is a local, synchronous
        SQLite lookup (no network), so this check happens immediately,
        before any worker thread is spun up.
        """
        cached = self.container.word_service.get_cached(word)
        if cached:
            self._handle_duplicate_word(cached)
            return
        self._run_add_word_worker(word)

    def _handle_duplicate_word(self, existing) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Word already exists")
        box.setText(
            f"'{existing.display_form}' is already in your vocabulary.\n\n"
            "What would you like to do?"
        )
        view_button = box.addButton("View existing", QMessageBox.ButtonRole.AcceptRole)
        refresh_button = box.addButton("Refresh data", QMessageBox.ButtonRole.ActionRole)
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.exec()

        clicked = box.clickedButton()
        if clicked is view_button:
            self.middle_panel.display_word(existing)
        elif clicked is refresh_button:
            self._run_refresh_word_worker(existing.id)

    def _run_add_word_worker(self, word: str) -> None:
        self.left_panel.set_loading(True)
        service = self.container.word_service
        csv_errors: list[Exception] = []

        worker = AsyncWorker(
            lambda: service.add_word(word, on_csv_error=csv_errors.append), self
        )
        worker.succeeded.connect(lambda w: self._on_word_added(w, csv_errors))
        worker.failed.connect(self._on_add_word_failed)
        worker.finished_work.connect(lambda: self.left_panel.set_loading(False))
        self._active_worker = worker
        worker.start()

    def _run_refresh_word_worker(self, word_id: int) -> None:
        self.left_panel.set_loading(True)
        service = self.container.word_service
        csv_errors: list[Exception] = []

        worker = AsyncWorker(
            lambda: service.refresh_word(word_id, on_csv_error=csv_errors.append), self
        )
        worker.succeeded.connect(lambda w: self._on_word_added(w, csv_errors))
        worker.failed.connect(self._on_add_word_failed)
        worker.finished_work.connect(lambda: self.left_panel.set_loading(False))
        self._active_worker = worker
        worker.start()

    def _on_word_added(self, word, csv_errors: list[Exception]) -> None:
        self.refresh_word_list()
        self.refresh_stats()
        self.middle_panel.display_word(word)
        self.left_panel.select_word(word.id)
        if csv_errors:
            # The list is populated by `on_csv_error`, which `WordService`
            # calls on the worker thread — safe here because this slot
            # itself only runs once Qt delivers the `succeeded` signal on
            # the main thread, per the "log the error and notify the
            # user" requirement (SQLite already committed successfully).
            QMessageBox.warning(
                self,
                "Saved, but CSV sync failed",
                f"'{word.display_form}' was saved to your database, but updating "
                f"data/vocabulary.csv failed:\n\n{csv_errors[0]}",
            )

    def _on_add_word_failed(self, message: str) -> None:
        QMessageBox.warning(self, "Couldn't add word", message)

    def _on_related_word_clicked(self, related_word: str) -> None:
        cached = self.container.word_service.get_cached(related_word)
        if cached:
            self.refresh_word_list()
            self.middle_panel.display_word(cached)
            return

        reply = QMessageBox.question(
            self,
            "Add to Vocabulary",
            f"'{related_word}' isn't in your vocabulary yet. Add it now?",
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._run_add_word_worker(related_word)

    # --- Word actions -------------------------------------------------------

    def _on_favorite_toggled(self, word_id: int) -> None:
        self.container.word_service.toggle_favorite(word_id)
        self._on_word_selected(word_id)
        self.refresh_word_list()

    def _on_delete_word(self, word_id: int) -> None:
        reply = QMessageBox.question(self, "Delete word", "Remove this word from your collection?")
        if reply != QMessageBox.StandardButton.Yes:
            return
        self.container.word_service.delete_word(word_id)
        self.middle_panel.show_empty_state()
        self.refresh_word_list()
        self.refresh_stats()

    def _play_audio(self, word_id: int, accent: str) -> None:
        with self.container.uow_factory() as uow:
            word = uow.words.get_by_id_eager(word_id)
        if not word:
            return
        path = word.audio_uk_path if accent == "uk" else word.audio_us_path
        if not path or not Path(path).exists():
            QMessageBox.information(self, "Audio unavailable", f"No {accent.upper()} audio was found for this word.")
            return
        self._media_player.setSource(QUrl.fromLocalFile(path))
        self._media_player.play()

    # --- Practice modes -------------------------------------------------------

    def _start_review(self) -> None:
        words = list(self.container.srs_service.get_due_words())
        if not words:
            QMessageBox.information(self, "Review Queue", "No words are due for review right now. 🎉")
            return
        dialog = FlashcardDialog(words, self.container.srs_service, self)
        dialog.exec()
        self.refresh_stats()
        self.refresh_word_list()

    def _start_quiz(self) -> None:
        questions = self.container.quiz_service.generate_quiz(quiz_type=QuizType.MULTIPLE_CHOICE, count=10)
        if not questions:
            QMessageBox.information(self, "Quiz Mode", "Add a few words first — quizzes need at least one word.")
            return
        dialog = QuizDialog(questions, self)
        dialog.exec()

    def _start_flashcards(self) -> None:
        words = list(self.container.word_service.search(""))
        if not words:
            QMessageBox.information(self, "Flashcard Mode", "Add some words first to build your deck.")
            return
        dialog = FlashcardDialog(words, self.container.srs_service, self)
        dialog.exec()
        self.refresh_stats()
        self.refresh_word_list()

    # --- Import / Export / Backup ----------------------------------------------

    def _import_csv(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(self, "Import CSV", "", "CSV Files (*.csv)")
        if not path_str:
            return
        path = Path(path_str)
        service = self.container.csv_io_service

        worker = AsyncWorker(lambda: service.import_csv(path), self)
        worker.succeeded.connect(self._on_import_finished)
        worker.failed.connect(lambda msg: QMessageBox.warning(self, "Import failed", msg))
        self._active_worker = worker
        worker.start()

    def _on_import_finished(self, result) -> None:
        imported, errors = result
        message = f"Imported {imported} word(s)."
        if errors:
            message += f"\n\n{len(errors)} failed:\n" + "\n".join(errors[:10])
        QMessageBox.information(self, "Import complete", message)
        self.refresh_word_list()
        self.refresh_stats()

    def _export_csv(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(self, "Export CSV", "vocabulary.csv", "CSV Files (*.csv)")
        if not path_str:
            return
        try:
            count = self.container.csv_io_service.export_csv(Path(path_str))
            QMessageBox.information(self, "Export complete", f"Exported {count} row(s) to CSV.")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Export failed", str(exc))

    def _export_excel(self) -> None:
        path_str, _ = QFileDialog.getSaveFileName(self, "Export Excel", "vocabulary.xlsx", "Excel Files (*.xlsx)")
        if not path_str:
            return
        try:
            count = self.container.excel_io_service.export_excel(Path(path_str))
            QMessageBox.information(self, "Export complete", f"Exported {count} row(s) to Excel.")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Export failed", str(exc))

    def _backup_database(self) -> None:
        try:
            path = self.container.backup_service.create_backup()
            QMessageBox.information(self, "Backup complete", f"Database backed up to:\n{path}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Backup failed", str(exc))

    def _restore_database(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(self, "Restore Database", "", "SQLite DB (*.db)")
        if not path_str:
            return
        reply = QMessageBox.question(
            self, "Restore database", "This will overwrite your current data. Continue?"
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            self.container.backup_service.restore_backup(Path(path_str))
            QMessageBox.information(self, "Restore complete", "Please restart the application.")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Restore failed", str(exc))
