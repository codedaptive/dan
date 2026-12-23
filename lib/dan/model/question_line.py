import re
from dataclasses import replace

from dan.model.closed_question import ClosedQuestion
from dan.model.question_record import QuestionRecord


class QuestionLine:
    FORM = re.compile(r"^- ([A-Za-z0-9._-]+) \| ")
    HEADER = ["# Open questions for the user", ""]
    _HEAD = re.compile(r"(\d{4}-\d{2}-\d{2}) (.+)")
    _CLOSING = re.compile(r" \| (\d{4}-\d{2}-\d{2}) (answered|withdrawn)(?: by (.*?))?: ")

    @staticmethod
    def format(record: QuestionRecord) -> str:
        if not record.date and not record.who:
            return f"- {record.id} | {record.text}"
        return f"- {record.id} | {record.date} {record.who} | {record.text}"

    @classmethod
    def parse(cls, line: str) -> QuestionRecord | None:
        match = cls.FORM.match(line)
        if not match:
            return None
        body = line[match.end():]
        head, separator, text = body.partition(" | ")
        if separator and (fields := cls._HEAD.fullmatch(head)):
            return QuestionRecord(match[1], fields[1], fields[2], text)
        return QuestionRecord(match[1], "", "", body)

    @classmethod
    def closed(cls, closed: ClosedQuestion) -> str:
        by = "" if closed.who is None else f" by {closed.who}"
        return f"{cls.format(closed.question)} | {closed.date} {closed.outcome}{by}: {closed.text}"

    @classmethod
    def parse_closed(cls, line: str) -> ClosedQuestion | None:
        question = cls.parse(line)
        if question is None or not (match := cls._CLOSING.search(question.text)):
            return None
        date, outcome, who = match.groups()
        return ClosedQuestion(replace(question, text=question.text[:match.start()]),
                              outcome, date, who, question.text[match.end():])
