from dataclasses import dataclass


@dataclass(frozen=True)
class QuestionRecord:
    id: str
    date: str
    who: str
    text: str
