# codechi:test zut
import pytest

from dan.model.closed_question import ClosedQuestion
from dan.model.question_line import QuestionLine
from dan.model.question_record import QuestionRecord


@pytest.mark.parametrize(
    ("line", "record"),
    [
        ("- q1 | 2026-01-01 A | First? | Options: (a) yes; (b) no",
         QuestionRecord("q1", "2026-01-01", "A", "First? | Options: (a) yes; (b) no")),
        ("- Q.1_a-2 | 2026-01-02 B | Second?",
         QuestionRecord("Q.1_a-2", "2026-01-02", "B", "Second?")),
        ("- q1 | Some question text",
         QuestionRecord("q1", "", "", "Some question text")),
        ("- q4 | Legacy? | Options: (a) yes; (b) no",
         QuestionRecord("q4", "", "", "Legacy? | Options: (a) yes; (b) no")),
        ("- not a question", None),
        ("# Open questions for the user", None),
        ("", None),
    ],
)
def test_question_line_format_parse(line, record):
    assert QuestionLine.parse(line) == record
    if record is not None:
        assert QuestionLine.format(record) == line


@pytest.mark.parametrize(
    ("line", "closed"),
    [
        ("- q2 | 2026-01-02 B | Second? | 2026-01-05 answered by D: Yes",
         ClosedQuestion(QuestionRecord("q2", "2026-01-02", "B", "Second?"),
                        "answered", "2026-01-05", "D", "Yes")),
        ("- q3 | 2026-01-03 C | Third? | 2026-01-06 withdrawn by E: moot",
         ClosedQuestion(QuestionRecord("q3", "2026-01-03", "C", "Third?"),
                        "withdrawn", "2026-01-06", "E", "moot")),
        ("- q2 | 2026-01-02 B | Second? | 2026-01-05 withdrawn: moot",
         ClosedQuestion(QuestionRecord("q2", "2026-01-02", "B", "Second?"),
                        "withdrawn", "2026-01-05", None, "moot")),
        ("- q1 | 2026-01-01 A | First? | Options: (a) yes; (b) no | Recommend: yes | 2026-01-04 answered by D: Yes",
         ClosedQuestion(QuestionRecord("q1", "2026-01-01", "A",
                                       "First? | Options: (a) yes; (b) no | Recommend: yes"),
                        "answered", "2026-01-04", "D", "Yes")),
        ("- q5 | Legacy? | 2026-01-05 answered by D: Yes",
         ClosedQuestion(QuestionRecord("q5", "", "", "Legacy?"),
                        "answered", "2026-01-05", "D", "Yes")),
        ("- q2 | 2026-01-02 B | Second?", None),
        ("- not a question", None),
        ("", None),
    ],
)
def test_question_line_closed_parse_closed(line, closed):
    assert QuestionLine.parse_closed(line) == closed
    if closed is not None:
        assert QuestionLine.closed(closed) == line
