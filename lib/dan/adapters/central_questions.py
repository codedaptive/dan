from typing import Literal

from dan.model.central_questions_error import CENTRAL_QUESTIONS_ERROR
from dan.model.question_record import QuestionRecord
from dan.model.team_memory_error import TeamMemoryError


class CentralQuestions:
    def ask(self, question: QuestionRecord) -> None:
        raise TeamMemoryError(CENTRAL_QUESTIONS_ERROR)

    def close(self, id: str, outcome: Literal["answered", "withdrawn"], text: str,
              date: str, who: str) -> None:
        raise TeamMemoryError(CENTRAL_QUESTIONS_ERROR)

    def open_questions(self) -> list[QuestionRecord]:
        return []

    def used(self, id: str) -> bool:
        return False

    def stray_lines(self) -> list[str]:
        return []
