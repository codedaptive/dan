from collections.abc import Collection, Iterable

from dan.model.question_record import QuestionRecord


def seat_questions(
    questions: Iterable[QuestionRecord], seat: str, *, seats: Collection[str],
) -> list[QuestionRecord]:
    if not seat:
        return []
    matched = []
    for question in questions:
        origin = question.origin
        if (origin if origin is not None and origin in seats else question.who) == seat:
            matched.append(question)
    return matched
