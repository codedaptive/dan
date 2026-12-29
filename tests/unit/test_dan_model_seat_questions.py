# codechi:test zut
import pytest

from dan.model.question_record import QuestionRecord


@pytest.mark.parametrize(
    ("rows", "seat", "seats", "expected"),
    [
        pytest.param(
            [("q9", "2026-02-03", "shared", "Later?", None),
             ("q3", "2026-02-01", "runtime", "Other?", None),
             ("q1", "2026-01-01", "shared", "Earlier?", None)],
            "shared", [], [0, 2], id="mixed-roles-input-order"),
        pytest.param([], "shared", [], [], id="empty-input"),
        pytest.param([("q1", "2026-01-01", "runtime", "Other?", None)],
                     "shared", [], [], id="none-for-seat"),
        pytest.param([("q1", "", "", "Legacy?", None),
                      ("q2", "2026-01-01", "shared", "Question?", None)],
                     "", [], [], id="empty-seat"),
        pytest.param([("q1", "2026-01-01", "Shared", "Case?", None),
                      ("q2", "2026-01-02", "Shared Coordinator", "Display?", None),
                      ("q3", "2026-01-03", "shared", "Exact?", None)],
                     "shared", [], [2], id="exact-case-not-display-name"),
        pytest.param([("q1", "", "", "Legacy?", None),
                      ("q2", "2026-01-01", "shared", "Owned?", None)],
                     "shared", [], [1], id="legacy-empty-who"),
        pytest.param([("q1", "2026-01-01", "Proxy-Dan2x", "Filed?", "Shared-Dan2x")],
                     "Shared-Dan2x", ["Proxy-Dan2x", "Shared-Dan2x"], [0],
                     id="proxy-belongs-to-origin"),
        pytest.param([("q1", "2026-01-01", "Proxy-Dan2x", "Filed?", "Shared-Dan2x")],
                     "Proxy-Dan2x", ["Proxy-Dan2x", "Shared-Dan2x"], [],
                     id="proxy-not-filer"),
        pytest.param([("q1", "2026-01-01", "Runtime-Dan2x", "Filed?", "Unknown-Dan2x")],
                     "Runtime-Dan2x", ["Runtime-Dan2x", "Orc-Dan2x"], [0],
                     id="unknown-origin-falls-back-to-filer"),
        pytest.param([("q1", "2026-01-01", "Runtime-Dan2x", "Filed?", "Unknown-Dan2x")],
                     "Unknown-Dan2x", ["Runtime-Dan2x", "Orc-Dan2x"], [],
                     id="unknown-origin-does-not-own"),
        pytest.param([("q1", "2026-01-01", "Runtime-Dan2x", "Filed?", "Orc-Dan2x")],
                     "Runtime-Dan2x", [], [0], id="empty-seats-falls-back-to-filer"),
        pytest.param([("q1", "2026-01-01", "Runtime-Dan2x", "Filed?", "orc-dan2x")],
                     "Runtime-Dan2x", ["Runtime-Dan2x", "Orc-Dan2x"], [0],
                     id="origin-case-difference-falls-back-to-filer"),
        pytest.param([("q1", "2026-01-01", "Runtime-Dan2x", "Filed?", "orc")],
                     "Runtime-Dan2x", ["Runtime-Dan2x", "Orc-Dan2x"], [0],
                     id="origin-short-key-falls-back-to-filer"),
    ],
)
def test_seat_questions(rows, seat, seats, expected):
    from dan.model.seat_questions import seat_questions

    questions = [QuestionRecord(id, date, who, text, origin=origin) if origin is not None
                 else QuestionRecord(id, date, who, text)
                 for id, date, who, text, origin in rows]
    assert seat_questions(iter(questions), seat, seats=seats) == [questions[index] for index in expected]
