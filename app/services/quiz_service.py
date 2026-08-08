"""
Quiz generation service.

Generates self-contained quiz questions from the local word collection.
No network calls — everything is drawn from already-cached data, so
quizzes work fully offline.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from app.core.constants import QuizType
from app.database.models.word import Word
from app.database.unit_of_work import UnitOfWorkFactory


@dataclass(slots=True)
class QuizQuestion:
    quiz_type: QuizType
    word_id: int
    prompt: str
    correct_answer: str
    choices: list[str] = field(default_factory=list)  # populated for choice-based types


class QuizService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def generate_quiz(
        self, *, quiz_type: QuizType, count: int = 10, only_due: bool = False
    ) -> list[QuizQuestion]:
        with self._uow_factory() as uow:
            pool = list(uow.words.list_due_for_review() if only_due else uow.words.list_all())

        eligible = [w for w in pool if w.senses]
        if not eligible:
            return []

        random.shuffle(eligible)
        sample = eligible[:count]

        builders = {
            QuizType.MULTIPLE_CHOICE: self._build_multiple_choice,
            QuizType.FILL_IN_BLANK: self._build_fill_in_blank,
            QuizType.TYPING: self._build_typing,
            QuizType.MEANING_MATCH: self._build_meaning_match,
            QuizType.SYNONYM_MATCH: self._build_synonym_match,
            QuizType.ANTONYM_MATCH: self._build_antonym_match,
        }
        builder = builders[quiz_type]

        questions: list[QuizQuestion] = []
        for word in sample:
            question = builder(word, eligible)
            if question:
                questions.append(question)
        return questions

    # --- Individual question builders --------------------------------------

    def _distractors(self, exclude_word_id: int, pool: list[Word], n: int) -> list[str]:
        candidates = [w.display_form for w in pool if w.id != exclude_word_id]
        random.shuffle(candidates)
        return candidates[:n]

    def _build_multiple_choice(self, word: Word, pool: list[Word]) -> QuizQuestion | None:
        sense = word.senses[0]
        distractors = self._distractors(word.id, pool, 3)
        choices = distractors + [word.display_form]
        random.shuffle(choices)
        return QuizQuestion(
            quiz_type=QuizType.MULTIPLE_CHOICE,
            word_id=word.id,
            prompt=f"Which word means: “{sense.definition_en}”?",
            correct_answer=word.display_form,
            choices=choices,
        )

    def _build_fill_in_blank(self, word: Word, pool: list[Word]) -> QuizQuestion | None:
        sense = next((s for s in word.senses if s.example_en), None)
        if not sense or not sense.example_en:
            return None
        blanked = sense.example_en.replace(word.display_form, "_____", 1)
        if blanked == sense.example_en:
            blanked = sense.example_en.replace(word.headword, "_____", 1)
        return QuizQuestion(
            quiz_type=QuizType.FILL_IN_BLANK,
            word_id=word.id,
            prompt=blanked,
            correct_answer=word.display_form,
        )

    def _build_typing(self, word: Word, pool: list[Word]) -> QuizQuestion | None:
        sense = word.senses[0]
        return QuizQuestion(
            quiz_type=QuizType.TYPING,
            word_id=word.id,
            prompt=f"Type the English word for: “{sense.meaning_fa or sense.definition_en}”",
            correct_answer=word.display_form,
        )

    def _build_meaning_match(self, word: Word, pool: list[Word]) -> QuizQuestion | None:
        sense = word.senses[0]
        distractor_pool = [w.senses[0].definition_en for w in pool if w.id != word.id and w.senses]
        random.shuffle(distractor_pool)
        choices = distractor_pool[:3] + [sense.definition_en]
        random.shuffle(choices)
        return QuizQuestion(
            quiz_type=QuizType.MEANING_MATCH,
            word_id=word.id,
            prompt=f"What does “{word.display_form}” mean?",
            correct_answer=sense.definition_en,
            choices=choices,
        )

    def _build_synonym_match(self, word: Word, pool: list[Word]) -> QuizQuestion | None:
        synonyms = word.senses[0].synonyms
        if not synonyms:
            return None
        correct = random.choice(synonyms)
        distractors = self._distractors(word.id, pool, 3)
        choices = distractors + [correct]
        random.shuffle(choices)
        return QuizQuestion(
            quiz_type=QuizType.SYNONYM_MATCH,
            word_id=word.id,
            prompt=f"Which word is a synonym of “{word.display_form}”?",
            correct_answer=correct,
            choices=choices,
        )

    def _build_antonym_match(self, word: Word, pool: list[Word]) -> QuizQuestion | None:
        antonyms = word.senses[0].antonyms
        if not antonyms:
            return None
        correct = random.choice(antonyms)
        distractors = self._distractors(word.id, pool, 3)
        choices = distractors + [correct]
        random.shuffle(choices)
        return QuizQuestion(
            quiz_type=QuizType.ANTONYM_MATCH,
            word_id=word.id,
            prompt=f"Which word is an antonym of “{word.display_form}”?",
            correct_answer=correct,
            choices=choices,
        )
