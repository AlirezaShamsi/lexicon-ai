"""
Composition root — the single place that wires concrete implementations
together and hands out fully-constructed services.

Keeping this separate from `main.py` makes it trivial to build an
alternate container for tests (e.g. pointing `Database` at an in-memory
SQLite file and stubbing out network-backed providers).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings, get_settings
from app.core.logging_config import configure_logging
from app.core.paths import AppPaths
from app.database.session import Database, create_database
from app.database.unit_of_work import UnitOfWorkFactory, make_unit_of_work_factory
from app.services.etymology.service import EtymologyService
from app.services.io.backup_service import BackupService
from app.services.io.csv_io import CsvIoService
from app.services.io.csv_sync_service import CsvSyncService
from app.services.io.excel_io import ExcelIoService
from app.services.media.audio_service import AudioService
from app.services.media.image_service import ImageService
from app.services.providers.registry import ProviderRegistry
from app.services.quiz_service import QuizService
from app.services.srs.srs_service import SrsService
from app.services.stats_service import StatsService
from app.services.translation.service import TranslationService
from app.services.word_family.service import WordFamilyService
from app.services.word_service import WordService


@dataclass
class Container:
    """Bag of fully-wired services and infrastructure, built once at startup."""

    settings: Settings
    paths: AppPaths
    database: Database
    uow_factory: UnitOfWorkFactory
    word_service: WordService
    srs_service: SrsService
    quiz_service: QuizService
    stats_service: StatsService
    csv_io_service: CsvIoService
    excel_io_service: ExcelIoService
    backup_service: BackupService
    csv_sync_service: CsvSyncService


def build_container(*, database_path=None) -> Container:
    """Construct the full dependency graph for the application."""
    settings = get_settings()
    paths = AppPaths(root=database_path.parent) if database_path else AppPaths()
    paths.ensure_directories()

    configure_logging(paths, level=settings.log_level)

    db_path = database_path or paths.database_path
    database = create_database(db_path)
    uow_factory = make_unit_of_work_factory(database)

    provider_registry = ProviderRegistry.from_settings(settings)
    translation_service = TranslationService.from_settings(settings)
    audio_service = AudioService(paths, timeout=settings.http_timeout_seconds)
    image_service = ImageService(settings, paths)
    etymology_service = EtymologyService.from_settings(settings)
    word_family_service = WordFamilyService.from_settings(settings)

    # `data/vocabulary.csv`, relative to the project's working directory,
    # per the "use a persistent file such as data/vocabulary.csv"
    # requirement — kept separate from the app-data root (which holds
    # cached media/backups) since this file is meant to be a
    # human-readable, user-visible export the person may want to find
    # next to wherever they're running the app from.
    csv_sync_path = Path("data") / "vocabulary.csv"
    csv_sync_service = CsvSyncService(csv_sync_path)

    word_service = WordService(
        uow_factory,
        provider_registry,
        translation_service,
        audio_service,
        image_service,
        etymology_service,
        word_family_service,
        csv_sync_service,
    )
    srs_service = SrsService(uow_factory)
    quiz_service = QuizService(uow_factory)
    stats_service = StatsService(uow_factory)
    csv_io_service = CsvIoService(uow_factory, word_service)
    excel_io_service = ExcelIoService(uow_factory)
    backup_service = BackupService(database, paths)

    return Container(
        settings=settings,
        paths=paths,
        database=database,
        uow_factory=uow_factory,
        word_service=word_service,
        srs_service=srs_service,
        quiz_service=quiz_service,
        stats_service=stats_service,
        csv_io_service=csv_io_service,
        excel_io_service=excel_io_service,
        backup_service=backup_service,
        csv_sync_service=csv_sync_service,
    )
