#!/opt/homebrew/bin/python3 -u
"""wo-hold marks an open work order as held on purpose, with its ruling, and lifts the mark and a land-hold on its
queue entry (moot #3921, 2026-11-12: v2-SubstrateTypes, kept on its branch by R-340 item 2,
was reported as stalled every patrol round)."""
import contextlib
import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_hold")


class FakeTeam:
    def __init__(self, d):
        self.dir = Path(d)
        self.repo = Path(d)
        (self.dir / "wo").mkdir()
        (self.dir / "queue").mkdir()

    wo_file = cl.Team.wo_file
    wo = cl.Team.wo
    save_wo = cl.Team.save_wo


def args(wo=None, because=None, release=False):
    return SimpleNamespace(wo=wo, because=because, release=release)


def run(team, a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cl.cmd_wo_hold(team, a)
    return buf.getvalue()


def test_hold_list_release():
    with tempfile.TemporaryDirectory() as d:
        team = FakeTeam(d)
        team.save_wo({"wo": "v2-SubstrateTypes", "zone": "SubstrateTypes", "tree": "/x", "base": "b"})
        team.save_wo({"wo": "other", "zone": "Z", "tree": "/y", "base": "b"})
        run(team, args("v2-SubstrateTypes", because="R-340 item 2, R-341 item 4"))
        held = json.loads(team.wo_file("v2-SubstrateTypes").read_text())["held"]
        assert held["because"] == "R-340 item 2, R-341 item 4" and held["at"], held
        listed = run(team, args())
        assert "v2-SubstrateTypes" in listed and "R-340 item 2" in listed and "other" not in listed, listed
        run(team, args("v2-SubstrateTypes", release=True))
        assert "held" not in json.loads(team.wo_file("v2-SubstrateTypes").read_text())
        assert run(team, args()) == ""


def test_hold_needs_a_reason():
    with tempfile.TemporaryDirectory() as d:
        team = FakeTeam(d)
        team.save_wo({"wo": "w", "zone": "Z", "tree": "/x", "base": "b"})
        for because in (None, "  "):
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    cl.cmd_wo_hold(team, args("w", because=because))
            except SystemExit as e:
                assert e.code == 2, e.code
            else:
                raise AssertionError("a hold with no reason was accepted")
        assert "held" not in json.loads(team.wo_file("w").read_text())


def test_release_of_an_unheld_work_order_is_refused():
    with tempfile.TemporaryDirectory() as d:
        team = FakeTeam(d)
        team.save_wo({"wo": "w", "zone": "Z", "tree": "/x", "base": "b"})
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                cl.cmd_wo_hold(team, args("w", release=True))
        except SystemExit as e:
            assert e.code == 2, e.code
        else:
            raise AssertionError("released a work order that was not held")


class QueueHoldTests(unittest.TestCase):
    def test_held_queue_actions(self):
        for action in ("release", "next"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as d:
                team = FakeTeam(d)
                team.save_wo({"wo": "w", "zone": "Z", "tree": "/x", "base": "b"})
                entry = team.dir / "queue" / "2026-w.json"
                queued = {"wos": ["w"], "queued": "2026", "tips": [["w", "0123456789abcdef0123456789abcdef01234567"]]}
                entry.write_text(json.dumps(queued))
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    cl.cmd_land_hold(team, args("w", because="quiet window"))
                    assert json.loads(entry.read_text())["hold"]["because"] == "quiet window"
                    exit_code = None
                    try:
                        if action == "release":
                            cl.cmd_wo_hold(team, args("w", release=True))
                        else:
                            cl.cmd_land_next(team, args("w"))
                    except SystemExit as e:
                        exit_code = e.code
                if action == "release":
                    assert exit_code is None, f"release exited {exit_code}: {stderr.getvalue()}"
                    assert json.loads(entry.read_text()) == queued
                else:
                    assert exit_code not in (None, 0), f"next succeeded: {stdout.getvalue()}"
                    assert "is held" in stderr.getvalue()
                    assert entry.exists()
                    assert list((team.dir / "queue").iterdir()) == [entry]
                    assert json.loads(entry.read_text())["hold"]["because"] == "quiet window"


if __name__ == "__main__":
    suite = unittest.TestSuite(unittest.FunctionTestCase(test) for test in (
        test_hold_list_release, test_hold_needs_a_reason, test_release_of_an_unheld_work_order_is_refused))
    suite.addTest(QueueHoldTests("test_held_queue_actions"))
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)
