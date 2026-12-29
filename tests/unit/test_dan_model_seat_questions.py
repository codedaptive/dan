# codechi:test zut
import pytest

from dan.model.question_record import QuestionRecord


@pytest.mark.parametrize(
    ("rows", "seat", "expected"),
    [
        pytest.param(
            [("q9", "2026-02-03", "shared", "Later?", None),
             ("q3", "2026-02-01", "runtime", "Other?", None),
             ("q1", "2026-01-01", "shared", "Earlier?", None)],
            "shared", [0, 2], id="mixed-roles-input-order"),
        pytest.param([], "shared", [], id="empty-input"),
        pytest.param([("q1", "2026-01-01", "runtime", "Other?", None)],
                     "shared", [], id="none-for-seat"),
        pytest.param([("q1", "", "", "Legacy?", None),
                      ("q2", "2026-01-01", "shared", "Question?", None)],
                     "", [], id="empty-seat"),
        pytest.param([("q1", "2026-01-01", "Shared", "Case?", None),
                      ("q2", "2026-01-02", "Shared Coordinator", "Display?", None),
                      ("q3", "2026-01-03", "shared", "Exact?", None)],
                     "shared", [2], id="exact-case-not-display-name"),
        pytest.param([("q1", "", "", "Legacy?", None),
                      ("q2", "2026-01-01", "shared", "Owned?", None)],
                     "shared", [1], id="legacy-empty-who"),
        pytest.param([("q1", "2026-01-01", "proxy", "Filed?", "shared")],
                     "shared", [0], id="proxy-belongs-to-origin"),
        pytest.param([("q1", "2026-01-01", "proxy", "Filed?", "shared")],
                     "proxy", [], id="proxy-not-filer"),
    ],
)
def test_seat_questions(rows, seat, expected):
    from dan.model.seat_questions import seat_questions

    questions = [QuestionRecord(id, date, who, text, origin=origin) if origin is not None
                 else QuestionRecord(id, date, who, text)
                 for id, date, who, text, origin in rows]
    assert seat_questions(iter(questions), seat) == [questions[index] for index in expected]
