# Lexicon AI

**A production-quality desktop app for learning English vocabulary — automatically.**

Type one word. Lexicon AI fetches its definition, IPA pronunciation, UK/US audio,
a representative image, synonyms and antonyms, etymology, related word forms, and a
natural Persian translation — all on its own, from real dictionary APIs, cached
forever in a local SQLite database. Includes a spaced-repetition review system
(SM-2), Quiz Mode, Flashcard Mode, CSV/Excel import and export (with automatic,
continuous CSV syncing), and database backup/restore.

Built by **[Alireza Shamsi](https://github.com/AlirezaShamsi)**.

---

## Table of contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Project architecture](#project-architecture)
- [Running tests](#running-tests)
- [Building a standalone executable](#building-a-standalone-executable)
- [Contributing / extending the app](#contributing--extending-the-app)
- [Troubleshooting](#troubleshooting)
- [License](#license)

---

## Features

### Core vocabulary lookup
- **Zero-effort word entry** — type a word, press Enter, everything else is fetched automatically.
- **Multiple dictionary sources** with automatic fallback: Free Dictionary API (no key needed), Oxford, Merriam-Webster.
- **Multi-sense support** — a word like "charge" keeps every distinct meaning (verb, noun, etc.), each with its own definition, example, synonyms, and antonyms.
- **Persian translation** for every definition and example, via a resilient fallback chain (official Google Cloud API if configured, then two independent free/keyless services, then LibreTranslate as a last resort).
- **Etymology** — real, sourced word-origin data from Wiktionary (prefix/root/suffix extracted from the source's own templates, never guessed). Explicitly shows "Etymology unavailable" rather than inventing anything.
- **Word family** — real related word forms via the Datamuse API.
- **UK/US pronunciation audio**, downloaded once and cached locally forever.
- **Representative images** for concrete nouns (Unsplash/Pexels, optional).

### Learning tools
- **Spaced repetition (SM-2 algorithm)** with an Again/Hard/Good/Easy review flow.
- **Quiz Mode** — 6 auto-generated question types (multiple choice, fill-in-blank, typing, meaning/synonym/antonym match), built entirely from your own saved words, works fully offline.
- **Flashcard Mode** — flip cards, grade your recall, feeds directly into the SRS scheduler.
- **Dashboard** — words learned, today's words, mastered count, review queue size, learning progress.

### Data management
- **Automatic CSV sync** — every word you add is immediately appended to `data/vocabulary.csv` (24 columns, UTF-8-SIG encoded so Persian text opens correctly in Excel on Windows), no manual export needed.
- **Manual CSV/Excel export**, CSV import (merges into your existing collection, skips duplicates).
- **Database backup/restore**, using SQLite's own transactionally-consistent backup API.
- **Duplicate-safe**: re-adding an existing word offers *View* or *Refresh* instead of silently creating a duplicate.

### Design
- Modern dark theme, rounded corners, no default-Qt look.
- Two-page layout: **Home** (add + search + your word list) and **Dashboard** (statistics, practice, library filters) — kept deliberately separate so the home screen stays focused.

---

## Screenshots

*(Add screenshots here once you have some — drop PNGs into a `docs/screenshots/` folder and reference them like `![Home screen](docs/screenshots/home.png)`.)*

---

## Quick start

### Requirements
- Python 3.12 or newer (**not** installed via the Microsoft Store — see [Troubleshooting](#troubleshooting))
- Windows, macOS, or Linux

### Install and run

```bash
git clone https://github.com/AlirezaShamsi/lexicon-ai.git
cd lexicon-ai

python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt

cp .env.example .env   # optional — the app works with zero configuration

python -m app.main
```

That's it. The Free Dictionary API (default provider) and the free translation
providers need no API key at all — try typing `meticulous` and pressing Enter.

---

## Configuration

Every setting lives in `.env` (copy `.env.example` to get started) and every value
is **optional**. Missing a key just removes that specific provider from its
fallback chain — nothing breaks.

| Variable | Purpose | Required? |
|---|---|---|
| `OXFORD_APP_ID` / `OXFORD_APP_KEY` | Oxford Dictionaries API | No — Free Dictionary API is the default and needs no key |
| `MERRIAM_WEBSTER_API_KEY` | Merriam-Webster API | No |
| `GOOGLE_TRANSLATE_API_KEY` | Official Google Cloud Translation API | No — two free, keyless translation fallbacks are used automatically |
| `MYMEMORY_CONTACT_EMAIL` | Raises MyMemory's free daily quota from ~5,000 to ~50,000 words | No |
| `UNSPLASH_ACCESS_KEY` / `PEXELS_API_KEY` | Representative images for concrete nouns | No — words are saved without an image if absent |

See `.env.example` for the full list with explanations.

---

## Project architecture

```
app/
├── core/                 Config, paths, logging, exceptions, constants, DI container
├── database/
│   ├── models/            SQLAlchemy ORM models (Word, WordSense, ReviewState, Category, Tag)
│   ├── repositories/       One repository per aggregate root — the only place SQL/ORM queries live
│   ├── unit_of_work.py     Bundles repositories under one transaction
│   ├── migrations.py       Lightweight auto-migration (adds new columns to an existing DB safely)
│   └── session.py          Engine/session lifecycle
├── services/
│   ├── providers/           Dictionary provider interface + Free Dictionary/Oxford/M-W + fallback registry
│   ├── translation/          Translation provider interface + 4 backends + fallback service
│   ├── etymology/             Etymology provider interface + Wiktionary-backed implementation
│   ├── word_family/            Word-family provider interface + Datamuse-backed implementation
│   ├── media/                   Audio/image download + local caching
│   ├── srs/                      Pure SM-2 scheduler (no I/O) + persistence-facing service
│   ├── io/                        CSV/Excel import-export, automatic CSV sync, backup/restore
│   ├── word_service.py            The orchestrator: cache-check → fetch → translate → enrich → persist → sync CSV
│   ├── quiz_service.py            Generates quiz questions from your own saved words (offline)
│   └── stats_service.py           Dashboard statistics
└── ui/                    PySide6 presentation layer (widgets/, dialogs/, workers/, main_window.py, theme.py)
```

**Design principles** (see `ARCHITECTURE.md` for the full writeup):
- **Repository + Unit of Work pattern** — services never touch `Session` directly, which is what makes "check the local cache before hitting the network" a two-line check and every service unit-testable with a fake in-memory database.
- **Provider abstraction with automatic fallback** — every external data source (dictionary, translation, etymology, word family, images) is an interface with a keyless-by-default implementation and a documented fallback chain. Adding a new source means writing one class.
- **No fabrication** — etymology and word-family data are either real (sourced, attributed) or explicitly marked "unavailable." Nothing is ever guessed to fill a gap.
- **DTOs decouple providers from the database** — no provider's raw API response ever reaches the ORM layer.

---

## Running tests

```bash
pip install -r requirements.txt
pytest tests/unit -v
```

63+ unit tests cover the SM-2 scheduler, every provider's response parser (tested
against realistically-shaped payloads), the CSV auto-sync service (one-row-per-word,
duplicate handling, UTF-8-SIG encoding, atomic writes), and the word-service
orchestration (cache hits, refresh, media-failure resilience).

---

## Building a standalone executable

```bash
pip install pyinstaller
pyinstaller lexicon_ai.spec
```

The output appears in `dist/LexiconAI/`. Build on the same OS you're targeting
(PyInstaller does not cross-compile).

---

## Contributing / extending the app

Pull requests are welcome. A few entry points if you want to extend it:

- **Add a new dictionary/translation/etymology/word-family provider**: implement the
  relevant `*Provider` abstract base class in `app/services/<domain>/base.py`, then
  add it to that domain's `*Service.from_settings()` fallback chain.
- **Add a new quiz type**: add a value to `QuizType` in `app/core/constants.py` and a
  `_build_*` method in `app/services/quiz_service.py`.
- **Add a UI feature**: widgets live in `app/ui/widgets/`, dialogs in
  `app/ui/dialogs/`; `MainWindow` in `app/ui/main_window.py` is the only place that
  wires widget signals to `Container` services.

Please run `pytest tests/unit` before opening a PR, and add tests for new
provider-parsing logic or service behavior — see existing tests in `tests/unit/`
for the pattern (canned/synthetic payloads, no live network calls in the suite).

---

## Troubleshooting

**`ImportError: DLL load failed while importing QtCore`** (Windows)
This is almost always caused by having Anaconda on your `PATH`, which shadows the
DLLs PySide6 needs with an incompatible version from a different Python install.
Fix: create your virtual environment with a python.org-installed Python
specifically (`py -0p` lists every Python install on your system), not whichever
`python` your `PATH` happens to resolve to first.

**Translation always comes back empty**
Check your internet connection and firewall. The app tries four independent
translation backends in order before giving up — if all four fail, it's very
likely a network/firewall issue rather than the app itself.

**A specific word's audio/image/etymology is missing**
This is often expected, not a bug — not every word has UK *and* US audio, a
sensible image, or a documented etymology in the free sources this app uses. The
word itself is still saved in full; missing media/etymology never blocks saving.

---

## License

*(Choose a license — MIT is a common default for portfolio projects. Add a
`LICENSE` file at the repo root and reference it here, e.g.: "This project is
licensed under the MIT License — see `LICENSE` for details.")*

---

## Author

**Alireza Shamsi**
GitHub: [github.com/AlirezaShamsi](https://github.com/AlirezaShamsi)
