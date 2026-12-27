# codechi:test zut
import sys
from types import SimpleNamespace
"""lane_entry_refused: set aside a non-current entry, wait on a review that is not land, else the hold's answer."""
from pathlib import Path


from dan.integration.lane_entry_refused import lane_entry_refused

P = Path("/q/20261120-000000-w.json")


def _never(*args):
    raise AssertionError(f"not expected: {args}")


def test_non_current_entry_is_set_aside_and_refused(capsys):
    aside = []
    assert lane_entry_refused(P, {"wos": ["w", "x"]}, lambda e: False, aside.append, _never, ports=SimpleNamespace(error=lambda msg: print(msg, file=sys.stderr))) is True
    assert aside == [P]
    assert capsys.readouterr().err == ("20261120-000000-w.json: a queue entry without current test and approval "
                                       "records; run land again for w, x\n")


def test_review_not_land_is_refused_without_set_aside_or_hold(capsys):
    assert lane_entry_refused(P, {"wo": "w", "review": "pending"}, lambda e: True, _never, _never, ports=SimpleNamespace(error=lambda msg: print(msg, file=sys.stderr))) is True
    assert capsys.readouterr().err == "w: its approval is not land\n"


def test_reviewed_entry_takes_the_holds_answer(capsys):
    entry = {"wo": "w", "review": "land"}
    seen = []
    assert lane_entry_refused(P, entry, lambda e: True, _never, lambda p, e: seen.append((p, e)) or True, ports=SimpleNamespace(error=lambda msg: print(msg, file=sys.stderr))) is True
    assert lane_entry_refused(P, entry, lambda e: True, _never, lambda p, e: False, ports=SimpleNamespace(error=lambda msg: print(msg, file=sys.stderr))) is False
    assert seen == [(P, entry)]
    assert capsys.readouterr().err == ""
