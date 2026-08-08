"""Quiz Mode dialog — walks through auto-generated questions."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.services.quiz_service import QuizQuestion


class QuizDialog(QDialog):
    def __init__(self, questions: list[QuizQuestion], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Quiz Mode")
        self.resize(480, 360)
        self._questions = questions
        self._index = 0
        self._correct_count = 0
        self._choice_buttons: list[QPushButton] = []
        self._build_ui()
        self._render_question()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        self.progress_label = QLabel()
        self.progress_label.setObjectName("MutedLabel")
        layout.addWidget(self.progress_label)

        self.prompt_label = QLabel()
        self.prompt_label.setObjectName("HeaderLabel")
        self.prompt_label.setWordWrap(True)
        layout.addWidget(self.prompt_label)

        self.choices_container = QVBoxLayout()
        layout.addLayout(self.choices_container)

        self.typing_input = QLineEdit()
        self.typing_input.setPlaceholderText("Type your answer…")
        self.typing_input.returnPressed.connect(self._submit_typed)
        layout.addWidget(self.typing_input)

        self.feedback_label = QLabel("")
        layout.addWidget(self.feedback_label)

        nav_row = QHBoxLayout()
        self.submit_button = QPushButton("Submit")
        self.submit_button.setObjectName("PrimaryButton")
        self.submit_button.clicked.connect(self._submit_typed)
        nav_row.addWidget(self.submit_button)
        self.next_button = QPushButton("Next →")
        self.next_button.clicked.connect(self._advance)
        self.next_button.setEnabled(False)
        nav_row.addWidget(self.next_button)
        layout.addLayout(nav_row)

    def _clear_choice_buttons(self) -> None:
        for button in self._choice_buttons:
            button.deleteLater()
        self._choice_buttons.clear()

    def _render_question(self) -> None:
        self._clear_choice_buttons()
        self.feedback_label.setText("")
        self.next_button.setEnabled(False)

        if self._index >= len(self._questions):
            self.prompt_label.setText(
                f"Quiz complete! Score: {self._correct_count}/{len(self._questions)}"
            )
            self.progress_label.setText("")
            self.typing_input.hide()
            self.submit_button.hide()
            self.next_button.setText("Close")
            self.next_button.setEnabled(True)
            self.next_button.clicked.disconnect()
            self.next_button.clicked.connect(self.accept)
            return

        question = self._questions[self._index]
        self.progress_label.setText(f"Question {self._index + 1} of {len(self._questions)}")
        self.prompt_label.setText(question.prompt)

        if question.choices:
            self.typing_input.hide()
            self.submit_button.hide()
            for choice in question.choices:
                button = QPushButton(choice)
                button.clicked.connect(lambda _, c=choice: self._submit_choice(c))
                self.choices_container.addWidget(button)
                self._choice_buttons.append(button)
        else:
            self.typing_input.show()
            self.submit_button.show()
            self.typing_input.clear()
            self.typing_input.setFocus()

    def _submit_choice(self, choice: str) -> None:
        question = self._questions[self._index]
        self._grade(choice, question)
        for button in self._choice_buttons:
            button.setEnabled(False)

    def _submit_typed(self) -> None:
        if self._index >= len(self._questions):
            return
        question = self._questions[self._index]
        answer = self.typing_input.text().strip()
        if not answer:
            return
        self._grade(answer, question)
        self.typing_input.setEnabled(False)
        self.submit_button.setEnabled(False)

    def _grade(self, given_answer: str, question: QuizQuestion) -> None:
        is_correct = given_answer.strip().lower() == question.correct_answer.strip().lower()
        if is_correct:
            self._correct_count += 1
            self.feedback_label.setText("✅ Correct!")
        else:
            self.feedback_label.setText(f"❌ Correct answer: {question.correct_answer}")
        self.next_button.setEnabled(True)

    def _advance(self) -> None:
        self._index += 1
        self.typing_input.setEnabled(True)
        self.submit_button.setEnabled(True)
        self._render_question()
