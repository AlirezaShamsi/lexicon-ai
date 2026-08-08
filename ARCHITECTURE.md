# Lexicon AI — Architecture

## Layers (strict dependency direction: UI -> Services -> Database -> Core)

```
app/
├── core/            # config, paths, logging, exceptions, constants, DI container
│   No dependency on anything else in the app.
│
├── database/         # SQLAlchemy models, repositories, Unit of Work
│   models/            One file per aggregate (Word, WordSense, ReviewState, Category, Tag).
│   repositories/      One repository per aggregate root; only place SQL/ORM queries live.
│   unit_of_work.py    Bundles repositories under one transaction.
│   Depends only on core/.
│
├── services/          # Business logic — orchestrates repositories + external providers
│   providers/          DictionaryProvider interface + Free Dictionary/Oxford/M-W + fallback registry.
│   translation/        TranslationProvider interface + Google/LibreTranslate + fallback service.
│   media/               Audio + image download/cache services.
│   srs/                  Pure SM-2 scheduler (no I/O) + SrsService (persistence glue).
│   io/                    CSV/Excel import-export, backup/restore.
│   word_service.py       The orchestrator: fetch -> translate -> download media -> persist.
│   quiz_service.py       Generates quiz questions from cached data (offline).
│   stats_service.py      Dashboard/progress statistics.
│   Depends on database/ and core/. Zero Qt imports — testable headless.
│
└── ui/                # PySide6 presentation layer
    widgets/             Left/Middle/Right panel widgets (composition, signals only).
    dialogs/             Quiz Mode, Flashcard Mode dialogs.
    workers/             AsyncWorker: runs service coroutines on a QThread.
    main_window.py       Controller: wires widget signals to Container services.
    theme.py             Dark QSS stylesheet.
    Depends on services/ only through the Container — never imports SQLAlchemy directly.
```

## Key design decisions

- **Repository + Unit of Work pattern**: services never touch `Session` directly. This
  is what makes "search the local cache before hitting the network" a two-line check
  in `WordService.add_word()`, and what makes every service testable with a fake
  in-memory database.
- **Provider abstraction with automatic fallback**: `DictionaryProvider` /
  `TranslationProvider` are abstract interfaces. Adding a new dictionary source means
  writing one class and adding it to `ProviderRegistry.from_settings()` — nothing else
  changes. Every provider is optional; missing API keys just remove that provider from
  the chain instead of crashing.
- **DTOs decouple providers from the database**: `WordData`/`SenseData` are the only
  shape the word service understands. No provider's raw JSON ever reaches the ORM layer.
- **SM-2 scheduler is a pure function**: `schedule_next_review()` takes/returns plain
  dataclasses with no I/O, so scheduling math is unit-tested in isolation (see
  `tests/unit/test_srs_scheduler.py`) without touching a database.
- **Naive UTC datetimes throughout**: SQLite has no timezone-aware datetime type and
  silently strips tzinfo on read. Rather than fight that, every datetime in the app is
  naive UTC, consistently, end to end (see `app/database/base.py` docstring).
- **AsyncWorker bridges asyncio and Qt**: dictionary/translation/media calls are async
  (httpx). Each runs to completion on a dedicated `QThread` via `asyncio.run()`, keeping
  the UI thread responsive without pulling in a Qt/asyncio integration library.
- **UnitOfWork eager-loads relations**: `WordRepository` always eager-loads
  `senses -> relations`, `tags`, `category`, `review_state` via `selectinload`, because
  every `Word` crosses a session boundary into the UI/service layer after the `with
  uow_factory()` block closes — lazy loading there would raise `DetachedInstanceError`.

## What's stubbed / next steps for a v2

- Oxford and Merriam-Webster providers are fully implemented but need real API keys
  (put them in `.env`) to activate; Free Dictionary API needs no key and runs by default.
- Image/audio SVG icon set: buttons currently use Unicode glyphs (★, ▶, 🗑) instead of a
  custom SVG icon set — swapping in `app/resources/icons/*.svg` + `QIcon` is straightforward.
- Categories/Tags management dialogs (add/rename/delete/assign-color) are supported at
  the repository/service layer (`get_or_create`) but have no dedicated UI dialog yet.
- Word-of-the-Day, learning calendar heatmap, and progress line charts are covered by
  `StatsService.get_daily_review_counts()` but have no chart widget wired up yet
  (recharts-style chart would live in `app/ui/widgets/progress_chart_widget.py`).
- Alembic migrations: `Database.create_all()` is used for fresh installs; once the schema
  changes after a real release, add `alembic init migrations` and a first revision.
