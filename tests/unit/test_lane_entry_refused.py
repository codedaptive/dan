"""lane_entry_refused: set aside a non-current entry, wait on a review that is not land, else the hold's answer."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))

from lane_entry_refused import lane_entry_refused  # noqa: E402

P = Path("/q/20261120-000000-w.json")


def _never(*args):
    raise AssertionError(f"not expected: {args}")


def test_non_current_entry_is_set_aside_and_refused(capsys):
    aside = []
    assert lane_entry_refused(P, {"wos": ["w", "x"]}, lambda e: False, aside.append, _never) is True
    assert aside == [P]
    assert capsys.readouterr().err == ("20261120-000000-w.json: a queue entry without current Stage 2/3 records; "
                                       "run land again for w, x\n")


def test_review_not_land_is_refused_without_set_aside_or_hold(capsys):
    assert lane_entry_refused(P, {"wo": "w", "review": "pending"}, lambda e: True, _never, _never) is True
    assert capsys.readouterr().err == "w: Stage 3 review is not land\n"


def test_reviewed_entry_takes_the_holds_answer(capsys):
    entry = {"wo": "w", "review": "land"}
    seen = []
    assert lane_entry_refused(P, entry, lambda e: True, _never, lambda p, e: seen.append((p, e)) or True) is True
    assert lane_entry_refused(P, entry, lambda e: True, _never, lambda p, e: False) is False
    assert seen == [(P, entry)]
    assert capsys.readouterr().err == ""
