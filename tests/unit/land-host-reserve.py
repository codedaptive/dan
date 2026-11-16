#!/opt/homebrew/bin/python3 -u
"""Stage 6 starts no new run on a reserved host, and host-reserve/host-release set and end a reservation (D510,
Orc-Aimodel #4461). A unit test: codeteam-land's Stage 6 collaborators are fakes and run/ is a temp folder."""
import contextlib
import importlib.machinery
import importlib.util
import io
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
loader = importlib.machinery.SourceFileLoader("cl_host_reserve", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

from codeteam_host_reservation import HostReservation  # noqa: E402

REMOTE = {"host": "alphaLLM", "path": "~/devlop/landing/x", "suite": "make test"}
LOCAL = {"host": "local", "local": True, "path": "/tmp/v", "suite": "make test"}
C = "c0ffee1234567890"


def team(stem="moot"):
    return SimpleNamespace(manifest=Path(f"/x/teams/{stem}.toml"), c=lambda key, default=None: default, v55=False)


def due(tier, home):
    with patch.object(cl, "HERE", home / "bin"), patch.object(cl, "halted", return_value=False), \
            patch.object(cl, "runner_unmoved", return_value=False), patch.object(cl, "stage6_target", return_value=C), \
            patch.object(cl, "alpha_cfg", return_value=tier), patch.object(cl, "validation_rows", return_value=[]), \
            patch.object(cl, "move_tip", return_value=None), patch.object(cl, "stage_rows", return_value=[]), \
            patch.object(cl, "validate_due", return_value=True), contextlib.redirect_stdout(io.StringIO()) as said:
        return cl.due_validation(team()), said.getvalue()


TMP = tempfile.TemporaryDirectory(prefix="land-host-reserve-")


def home():
    return Path(tempfile.mkdtemp(dir=TMP.name))


def test_unreserved_host_is_due():
    assert due(REMOTE, home())[0] == (REMOTE, C)


def test_reserved_host_starts_no_run_and_says_why_once():
    h = home()
    HostReservation(h / "run").take("alphaLLM", 30, "aimodel", "S-208 timed run", cl.time.time())
    first, said = due(REMOTE, h)
    assert first is None
    assert said.startswith("Stage 6 at c0ffee1234 waits: alphaLLM is reserved by aimodel until ")
    assert said.rstrip().endswith("(S-208 timed run)")
    again, said_again = due(REMOTE, h)
    assert again is None and said_again == ""


def test_expired_reservation_holds_nothing():
    h = home()
    HostReservation(h / "run").take("alphaLLM", 1, "aimodel", "timed", cl.time.time() - 120)
    assert due(REMOTE, h)[0] == (REMOTE, C)


def test_local_tier_ignores_a_reservation():
    h = home()
    HostReservation(h / "run").take("local", 30, "aimodel", "timed", cl.time.time())
    assert due(LOCAL, h)[0] == (LOCAL, C)


def run_cmd(fn, stem, h, **args):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with patch.object(cl, "HERE", h / "bin"), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            fn(team(stem), SimpleNamespace(**args))
        except SystemExit as ex:
            code = ex.code
    return code, out.getvalue(), err.getvalue()


def test_host_reserve_then_release_by_the_same_team():
    h = home()
    code, out, _ = run_cmd(cl.cmd_host_reserve, "aimodel", h, host="alphaLLM", minutes=20.0, reason="S-208")
    assert code == 0 and out.startswith("alphaLLM reserved by aimodel until ")
    assert HostReservation(h / "run").held("alphaLLM", cl.time.time())["by"] == "aimodel"
    assert run_cmd(cl.cmd_host_release, "aimodel", h, host="alphaLLM")[:2] == (0, "alphaLLM released\n")
    assert HostReservation(h / "run").held("alphaLLM", cl.time.time()) is None


def test_host_reserve_over_the_cap_and_release_by_another_team_are_refused():
    h = home()
    code, _, err = run_cmd(cl.cmd_host_reserve, "aimodel", h, host="alphaLLM", minutes=600.0, reason="long")
    assert code == cl.REFUSED and "at most 90 minutes" in err
    run_cmd(cl.cmd_host_reserve, "aimodel", h, host="alphaLLM", minutes=20.0, reason="S-208")
    code, _, err = run_cmd(cl.cmd_host_release, "moot", h, host="alphaLLM")
    assert code == cl.REFUSED and "reserved by another team, not moot" in err


def test_restart_targets_the_new_module():
    assert cl.restart_targets(["share/codeteam_host_reservation.py"])["runners"]


failed = 0
for name, test in list(globals().items()):
    if name.startswith("test_") and callable(test):
        try:
            test()
            print(f"PASS {name}")
        except Exception as exc:
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
TMP.cleanup()
print(f"{failed} failed" if failed else "all passed")
sys.exit(bool(failed))
