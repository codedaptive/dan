from dataclasses import dataclass

from dan.model.question_record import QuestionRecord


@dataclass(frozen=True)
class ClosedQuestion:
    question: QuestionRecord
    outcome: str
    date: str
    who: str | None
    text: str
