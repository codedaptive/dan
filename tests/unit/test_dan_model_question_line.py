# codechi:test zut
from dataclasses import replace

import pytest

from dan.model.closed_question import ClosedQuestion
from dan.model.question_line import QuestionLine
from dan.model.question_record import QuestionRecord


@pytest.mark.parametrize(
    ("line", "record", "origin"),
    [
        ("- q1 | 2026-01-01 A | First? | Options: (a) yes; (b) no",
         QuestionRecord("q1", "2026-01-01", "A", "First? | Options: (a) yes; (b) no"), None),
        ("- Q.1_a-2 | 2026-01-02 B | Second?",
         QuestionRecord("Q.1_a-2", "2026-01-02", "B", "Second?"), None),
        ("- q1 | Some question text",
         QuestionRecord("q1", "", "", "Some question text"), None),
        ("- q4 | Legacy? | Options: (a) yes; (b) no",
         QuestionRecord("q4", "", "", "Legacy? | Options: (a) yes; (b) no"), None),
        pytest.param("- q6 | 2026-01-04 proxy | Which option? | Options: yes, no | Origin: shared",
                     QuestionRecord("q6", "2026-01-04", "proxy", "Which option? | Options: yes, no"),
                     "shared", id="proxy-origin"),
        ("- not a question", None, None),
        ("# Open questions for the user", None, None),
        ("", None, None),
    ],
)
def test_question_line_format_parse(line, record, origin):
    parsed = QuestionLine.parse(line)
    if origin is not None:
        assert parsed is not None
        assert parsed.text == record.text
        assert parsed.origin == origin
        record = replace(record, origin=origin)
    assert parsed == record
    if record is not None:
        assert QuestionLine.format(record) == line


@pytest.mark.parametrize(
    ("line", "closed", "origin"),
    [
        ("- q2 | 2026-01-02 B | Second? | 2026-01-05 answered by D: Yes",
         ClosedQuestion(QuestionRecord("q2", "2026-01-02", "B", "Second?"),
                        "answered", "2026-01-05", "D", "Yes"), None),
        ("- q3 | 2026-01-03 C | Third? | 2026-01-06 withdrawn by E: moot",
         ClosedQuestion(QuestionRecord("q3", "2026-01-03", "C", "Third?"),
                        "withdrawn", "2026-01-06", "E", "moot"), None),
        ("- q2 | 2026-01-02 B | Second? | 2026-01-05 withdrawn: moot",
         ClosedQuestion(QuestionRecord("q2", "2026-01-02", "B", "Second?"),
                        "withdrawn", "2026-01-05", None, "moot"), None),
        ("- q1 | 2026-01-01 A | First? | Options: (a) yes; (b) no | Recommend: yes | 2026-01-04 answered by D: Yes",
         ClosedQuestion(QuestionRecord("q1", "2026-01-01", "A",
                                       "First? | Options: (a) yes; (b) no | Recommend: yes"),
                        "answered", "2026-01-04", "D", "Yes"), None),
        ("- q5 | Legacy? | 2026-01-05 answered by D: Yes",
         ClosedQuestion(QuestionRecord("q5", "", "", "Legacy?"),
                        "answered", "2026-01-05", "D", "Yes"), None),
        pytest.param("- q6 | 2026-01-04 proxy | Which option? | Origin: shared | 2026-01-05 answered by D: Yes",
                     ClosedQuestion(QuestionRecord("q6", "2026-01-04", "proxy", "Which option?"),
                                    "answered", "2026-01-05", "D", "Yes"),
                     "shared", id="proxy-origin-closed"),
        ("- q2 | 2026-01-02 B | Second?", None, None),
        ("- not a question", None, None),
        ("", None, None),
    ],
)
def test_question_line_closed_parse_closed(line, closed, origin):
    parsed = QuestionLine.parse_closed(line)
    if origin is not None:
        assert parsed is not None
        assert parsed.question.text == closed.question.text
        assert parsed.question.origin == origin
        closed = replace(closed, question=replace(closed.question, origin=origin))
    assert parsed == closed
    if closed is not None:
        assert QuestionLine.closed(closed) == line
