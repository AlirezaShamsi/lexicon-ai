"""
Word service — the core orchestrator behind "type one word, get
everything filled in automatically."

Flow for `add_word(word)`:
    1. Check the local cache. If found, the caller is expected to have
       already asked the user what to do (view / refresh) — see
       `MainWindow._on_add_word` — so reaching this method with an
       existing word simply returns it.
    2. Otherwise, fetch normalized data from the provider fallback chain.
    3. Translate every sense's definition/example into Persian.
    4. Fetch etymology and word-family data (best-effort, concurrently).
    5. Download UK/US audio and (for concrete nouns) one representative
       image (best-effort — never fails the whole word).
    6. Persist everything in a single SQLite transaction.
    7. Append/update the word's row in `data/vocabulary.csv` (best-effort
       — a CSV failure is logged/reported but never rolls back SQLite).

This class is UI-framework-agnostic (no Qt imports) so it can be driven
from a QThread worker, a CLI, or a test harness identically.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Callable

from app.core.exceptions import ImportExportError, LexiconError, MediaError
from app.database.models.review import ReviewState
from app.database.models.sense import WordRelation, WordSense
from app.database.models.word import Word
from app.database.unit_of_work import UnitOfWorkFactory
from app.services.dtos.etymology_data import EtymologyData
from app.services.dtos.word_data import SenseData, WordData
from app.services.etymology.service import EtymologyService
from app.services.io.csv_sync_service import CsvSyncService
from app.services.media.audio_service import AudioService
from app.services.media.image_service import ImageService
from app.services.providers.registry import ProviderRegistry
from app.services.translation.service import TranslationService
from app.services.word_family.service import WordFamilyService

logger = logging.getLogger(__name__)

CsvErrorCallback = Callable[[Exception], None]


def _numbered(values: list[str]) -> str:
    """Join non-empty values into one cell: single value as-is, else numbered."""
    cleaned = [v for v in values if v]
    if not cleaned:
        return ""
    if len(cleaned) == 1:
        return cleaned[0]
    return "  ".join(f"{i}. {v}" for i, v in enumerate(cleaned, start=1))


class WordService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        provider_registry: ProviderRegistry,
        translation_service: TranslationService,
        audio_service: AudioService,
        image_service: ImageService,
        etymology_service: EtymologyService,
        word_family_service: WordFamilyService,
        csv_sync_service: CsvSyncService,
    ) -> None:
        self._uow_factory = uow_factory
        self._providers = provider_registry
        self._translator = translation_service
        self._audio = audio_service
        self._images = image_service
        self._etymology = etymology_service
        self._word_family = word_family_service
        self._csv = csv_sync_service

    def get_cached(self, word: str) -> Word | None:
        with self._uow_factory() as uow:
            return uow.words.get_by_headword(word)

    # --- Add / Refresh ----------------------------------------------------------

    async def add_word(
        self,
        word: str,
        *,
        category_name: str | None = None,
        tag_names: list[str] | None = None,
        on_csv_error: CsvErrorCallback | None = None,
    ) -> Word:
        """Add `word` to the collection, fetching/translating/caching as needed.

        If the word already exists locally, it is returned unchanged with
        no network calls — callers that want to offer "View / Refresh"
        should check `get_cached()` themselves *before* calling this
        (see `MainWindow._on_add_word`), since silently refreshing here
        would surprise a caller who only meant to add a new word.
        """
        normalized = word.strip().lower()
        if not normalized:
            raise LexiconError("Please enter a word.")

        cached = self.get_cached(normalized)
        if cached:
            logger.info("'%s' served from local cache", normalized)
            return cached

        data = await self._fetch_and_enrich(normalized)
        media = await self._fetch_media(normalized, data)
        word_obj = self._persist_new(
            data, media=media, category_name=category_name, tag_names=tag_names or []
        )
        self._sync_csv(word_obj, on_csv_error)
        return word_obj

    async def refresh_word(
        self, word_id: int, *, on_csv_error: CsvErrorCallback | None = None
    ) -> Word:
        """Re-fetch a word from providers and overwrite its stored data.

        Used when the user explicitly chooses "Refresh" on a duplicate
        (see requirement: detect existing word -> offer View/Refresh/
        Update, never silently duplicate). Preserves the word's id,
        favorite status, category, tags, and review/SRS state.
        """
        with self._uow_factory() as uow:
            existing = uow.words.require_by_id(word_id)
            headword = existing.headword

        data = await self._fetch_and_enrich(headword)
        media = await self._fetch_media(headword, data)
        word_obj = self._persist_update(word_id, data, media=media)
        self._sync_csv(word_obj, on_csv_error)
        return word_obj

    async def _fetch_and_enrich(self, normalized: str) -> WordData:
        data = await self._providers.fetch(normalized)
        await self._translate_senses(data)

        # Etymology and word-family are independent, best-effort lookups —
        # run them concurrently so one slow provider doesn't serialize
        # behind the other. Both already degrade to "unavailable"/[]
        # internally on failure; nothing here needs to catch exceptions.
        etymology, word_family, explanation_fa = await asyncio.gather(
            self._etymology.fetch(normalized),
            self._word_family.fetch(normalized),
            self._build_persian_explanation(data),
        )
        data.etymology = etymology
        data.word_family = word_family
        data.explanation_fa = explanation_fa
        return data

    async def _fetch_media(self, normalized: str, data: WordData) -> dict:
        audio_uk_path = await self._safe_download_audio(normalized, "uk", data.audio_uk_url)
        audio_us_path = await self._safe_download_audio(normalized, "us", data.audio_us_url)
        image_path = await self._safe_fetch_image(data.image_query)
        return {
            "audio_uk_path": audio_uk_path,
            "audio_us_path": audio_us_path,
            "image_path": image_path,
        }

    async def _safe_download_audio(self, word: str, accent: str, url: str | None) -> str | None:
        try:
            return await self._audio.download_if_needed(word, accent, url)
        except MediaError:
            logger.warning("Skipping %s audio for '%s' after download failure", accent, word, exc_info=True)
            return None

    async def _safe_fetch_image(self, query: str | None) -> str | None:
        try:
            return await self._images.fetch_if_needed(query)
        except MediaError:
            logger.warning("Skipping image for query '%s' after download failure", query, exc_info=True)
            return None

    async def _translate_senses(self, data: WordData) -> None:
        for sense in data.senses:
            if not sense.meaning_fa:
                sense.meaning_fa = await self._translator.translate(sense.definition_en)
            if sense.example_en and not sense.example_fa:
                sense.example_fa = await self._translator.translate(sense.example_en)

    async def _build_persian_explanation(self, data: WordData) -> str | None:
        """A single, richer Persian paragraph distinct from the per-sense meaning.

        Best-effort: translates the combined English definitions as one
        passage (rather than sentence-by-sentence) so connecting words
        read more naturally. Returns None if translation is unavailable
        — the field is optional and never fabricated.

        Capped to the first few senses: a common word like "water" can
        have 15+ dictionary senses, and every per-sense meaning is
        already preserved individually (`WordSense.meaning_fa` / the
        numbered `persian_meaning_combined` rollup) regardless of this
        field. Concatenating *all* of them here would build a single
        multi-thousand-character passage that reliably exceeds every
        free translation backend's per-request limit, turning an
        optional "nice summary" field into a guaranteed failure — capping
        it keeps this field usefully translatable without losing any
        meaning from the record as a whole.
        """
        definitions = [s.definition_en for s in data.senses if s.definition_en][:3]
        if not definitions:
            return None
        combined_en = " ".join(definitions)
        return await self._translator.translate(combined_en)

    # --- Persistence --------------------------------------------------------

    def _apply_enrichment_fields(self, word: Word, data: WordData) -> None:
        meanings_fa = [s.meaning_fa for s in data.senses if s.meaning_fa]
        word.persian_meaning_combined = _numbered(meanings_fa) or None
        word.persian_explanation = data.explanation_fa
        word.word_family = data.word_family

        etymology: EtymologyData = data.etymology
        word.etymology_available = etymology.is_available
        word.etymology_origin = etymology.origin
        word.etymology_prefix = etymology.prefix
        word.etymology_root = etymology.root
        word.etymology_suffix = etymology.suffix
        word.etymology_root_meaning = etymology.root_meaning
        word.etymology_notes = etymology.historical_development
        word.etymology_source = etymology.source

    def _persist_new(
        self, data: WordData, *, media: dict, category_name: str | None, tag_names: list[str]
    ) -> Word:
        with self._uow_factory() as uow:
            word = Word(
                headword=data.headword,
                display_form=data.display_form,
                ipa=data.ipa,
                audio_uk_url=data.audio_uk_url,
                audio_us_url=data.audio_us_url,
                audio_uk_path=media["audio_uk_path"],
                audio_us_path=media["audio_us_path"],
                image_path=media["image_path"],
                cefr_level=data.cefr_level,
                frequency_score=data.frequency_score,
                source=data.source,
            )
            self._apply_enrichment_fields(word, data)

            if category_name:
                category = uow.categories.get_or_create(category_name)
                word.category_id = category.id

            uow.words.add(word)

            for tag_name in tag_names:
                tag = uow.tags.get_or_create(tag_name)
                word.tags.append(tag)

            self._add_senses(word, data.senses)
            uow.reviews.add(ReviewState(word_id=word.id))

            uow.words.session.flush()
            return uow.words.get_by_id_eager(word.id)

    def _persist_update(self, word_id: int, data: WordData, *, media: dict) -> Word:
        with self._uow_factory() as uow:
            word = uow.words.require_by_id(word_id)
            word.display_form = data.display_form
            word.ipa = data.ipa
            word.audio_uk_url = data.audio_uk_url
            word.audio_us_url = data.audio_us_url
            if media["audio_uk_path"]:
                word.audio_uk_path = media["audio_uk_path"]
            if media["audio_us_path"]:
                word.audio_us_path = media["audio_us_path"]
            if media["image_path"]:
                word.image_path = media["image_path"]
            word.cefr_level = data.cefr_level
            word.frequency_score = data.frequency_score
            word.source = data.source
            self._apply_enrichment_fields(word, data)

            word.senses.clear()
            uow.words.session.flush()
            self._add_senses(word, data.senses)

            uow.words.session.flush()
            return uow.words.get_by_id_eager(word_id)

    @staticmethod
    def _add_senses(word: Word, senses: list[SenseData]) -> None:
        """Attach new `WordSense` rows via the ORM relationship, not `session.add()`.

        This matters specifically for `_persist_update`: once
        `word.senses` has been lazy-loaded (which `.clear()` does), the
        SQLAlchemy Session considers that collection "already loaded" for
        the rest of this Session's lifetime. A *later* eager-reload query
        (`get_by_id_eager`, using `selectinload`) then silently skips
        re-populating it — collections SQLAlchemy already considers
        loaded are not refreshed by a subsequent `selectinload` in the
        same Session. Appending to `word.senses` directly (instead of
        `session.add(sense)`) keeps the in-memory collection correct
        without depending on a reload, sidestepping that trap entirely.
        """
        for index, sense_data in enumerate(senses):
            sense = WordSense(
                word_id=word.id,
                part_of_speech=sense_data.part_of_speech,
                order_index=index,
                definition_en=sense_data.definition_en,
                meaning_fa=sense_data.meaning_fa,
                example_en=sense_data.example_en,
                example_fa=sense_data.example_fa,
            )
            for synonym in sense_data.synonyms:
                sense.relations.append(WordRelation(relation_type="synonym", related_text=synonym))
            for antonym in sense_data.antonyms:
                sense.relations.append(WordRelation(relation_type="antonym", related_text=antonym))
            word.senses.append(sense)

    def _sync_csv(self, word: Word, on_csv_error: CsvErrorCallback | None) -> None:
        try:
            self._csv.sync_word(word)
        except ImportExportError as exc:
            logger.error("CSV auto-sync failed for '%s': %s", word.headword, exc)
            if on_csv_error:
                on_csv_error(exc)

    # --- Other operations -----------------------------------------------------

    def delete_word(self, word_id: int) -> None:
        with self._uow_factory() as uow:
            word = uow.words.require_by_id(word_id)
            headword = word.headword
            uow.words.delete(word)
        try:
            self._csv.remove_word(headword)
        except ImportExportError:
            logger.error("Could not remove '%s' from vocabulary.csv", headword, exc_info=True)

    def toggle_favorite(self, word_id: int) -> bool:
        with self._uow_factory() as uow:
            word = uow.words.require_by_id(word_id)
            word.is_favorite = not word.is_favorite
            is_favorite = word.is_favorite
            uow.words.session.flush()
            updated = uow.words.get_by_id_eager(word_id)
            self._sync_csv(updated, None)
            return is_favorite

    def search(self, query: str):
        with self._uow_factory() as uow:
            return uow.words.search(query) if query.strip() else uow.words.list_all()

    def list_favorites(self):
        with self._uow_factory() as uow:
            return uow.words.list_favorites()

    def list_recent(self, limit: int = 20):
        with self._uow_factory() as uow:
            return uow.words.list_recent(limit=limit)

    def set_category(self, word_id: int, category_name: str | None) -> None:
        with self._uow_factory() as uow:
            word = uow.words.require_by_id(word_id)
            if category_name:
                category = uow.categories.get_or_create(category_name)
                word.category_id = category.id
            else:
                word.category_id = None
