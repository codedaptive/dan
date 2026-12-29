from collections.abc import Iterable

from dan.model.question_record import QuestionRecord


def seat_questions(questions: Iterable[QuestionRecord], seat: str) -> list[QuestionRecord]:
    if not seat:
        return []
    return [question for question in questions
            if (question.who if question.origin is None else question.origin) == seat]
