#!/opt/homebrew/bin/python3 -u
"""Stage 6 cases that run the remote grep and tail through a real /bin/sh over a log in a temp folder, so they are
integration tests. ssh and findings are faked; nothing reaches a machine. The harness (`cl`, `rows`, `shell_ssh`,
`LOG`) is the unit file's, loaded here."""
import importlib.machinery
import importlib.util
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("land_failing_unit", str(ROOT / "tests" / "unit" / "land-failing-tests.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
unit = importlib.util.module_from_spec(spec)
loader.exec_module(unit)
cl = unit.cl
rows = unit.rows
shell_ssh = unit.shell_ssh
LOG = unit.LOG


def test_a_remote_failure_names_its_zones_and_tests_from_the_whole_log():
    out, calls = rows({"result": "fail", "tail": "error: test failed, to rerun pass `--lib`"}, LOG)
    assert [t["name"] for t in out] == ["AriaMcpKit", "GeniusLocusKit"], out
    assert out[0]["failing"] == ["dreaming::dreaming_pump_emits_think_events", "intake::encode_intake_parity"]
    assert len(calls) == 1 and "land-check-logs/" + "c" * 40 + ".log" in calls[0]


def test_failing_tests_alone_still_reach_the_suite_row():
    out, _ = rows({"result": "fail", "tail": ""}, "test a::b ... FAILED\n")
    assert out == [{"name": "suite", "result": "fail", "seconds": None, "failing": ["a::b"]}], out


def test_only_failure_lines_come_back_from_the_remote_read():
    with patch.object(cl, "ssh", shell_ssh(LOG + "error: 2 tests FAILED in this run\n", [])):
        got = cl.remote_failure_lines({}, "c" * 40)
    assert got.splitlines() == ["test dreaming::dreaming_pump_emits_think_events ... FAILED",
                                "test intake::encode_intake_parity ... FAILED",
                                "FAILED ZONES: AriaMcpKit GeniusLocusKit"], got


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:          # report every case, then fail once
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)
