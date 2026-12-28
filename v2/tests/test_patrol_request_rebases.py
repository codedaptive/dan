# codechi:test zut
import pytest

from dan.patrol.request_age_lines import request_age_lines
from dan.patrol.request_rebases import request_rebases


@pytest.mark.parametrize(
    "rebases,checks,held,expected",
    [
        pytest.param(2, None, frozenset(), [], id="two-rebases-no-checks"),
        pytest.param(3, None, frozenset(), ["loop: REBASED wo-a 3+ times"], id="three-rebases"),
        pytest.param(1, '{"carried_from": "a"}\n{"carried_from": "b"}\n'
                     '{"other": 1}\n{"carried_from": "c"}\n', frozenset(),
                     ["loop: REBASED wo-a 3+ times"], id="three-check-records"),
        pytest.param(0, '{"carried_from": "a"}\ngarbage\n{"carried_from": "b"}\n',
                     frozenset(), [], id="two-check-records-and-garbage"),
        pytest.param("5", None, frozenset(), [], id="string-count"),
        pytest.param(4, None, frozenset({"loop"}), [], id="held-zone"),
    ],
)
def test_request_rebases(patrol_inputs, tmp_path, rebases, checks, held, expected):
    land = tmp_path / "land"
    files = patrol_inputs(land).files
    if checks is not None:
        files.ensure_folder(land / "checks")
        files.write_text(land / "checks" / "wo-a.jsonl", checks)
    records = [{"zone": "loop", "wo": "wo-a", "rebases": rebases}]
    assert request_rebases(files, land, records, held) == expected


def test_request_age_lines(patrol_inputs, tmp_path):
    land = tmp_path / "land"
    tree = tmp_path / "work" / "wo-a"
    files = patrol_inputs(land, tree).files
    records = [{"zone": "loop", "wo": "wo-a", "tree": str(tree), "rebases": 3}]
    assert request_age_lines(files, land, records, {"loop": {}}, 1_800_000_000, frozenset()) == [
        "loop: REBASED wo-a 3+ times"
    ]
