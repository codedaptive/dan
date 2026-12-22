# codechi:test zut
import pytest
from dan.runtime.question import Question


@pytest.mark.parametrize("line,outcome,today,me,text,expected", [
    pytest.param(
        "- q1 | 2026-12-01 Bob | Which? | Options: (a) x; (b) y",
        "answered", "2026-12-22", "Designer-Dan", "take  b",
        "- q1 | 2026-12-01 Bob | Which? | Options: (a) x; (b) y | 2026-12-22 answered by Designer-Dan: take b",
        id="answered",
    ),
    pytest.param(
        "- q2 | 2026-12-01 orc | Ship it? | Recommend: yes | Detail: r.md",
        "withdrawn", "2026-12-22", "codeteam", "moot now",
        "- q2 | 2026-12-01 orc | Ship it? | Recommend: yes | Detail: r.md | 2026-12-22 withdrawn by codeteam: moot now",
        id="withdrawn",
    ),
    pytest.param(
        "- q3 | 2026-12-01 Bob | We keep x.", "answered", "2026-12-22", "", "ok",
        "- q3 | 2026-12-01 Bob | We keep x. | 2026-12-22 answered by Bob: ok",
        id="default-closer",
    ),
])
def test_question_close_line(runtime_session, line, outcome, today, me, text, expected):
    assert Question(runtime_session.ports).close_line(line, outcome, today, me, text) == expected
