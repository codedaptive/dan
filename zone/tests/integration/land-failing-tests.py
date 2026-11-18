#!/opt/homebrew/bin/python3 -u
"""Stage 6 joins codeteam-land's log reader to real /bin/sh, grep and tail.
ssh and findings are faked; independent copied logs stay local and nothing reaches a machine."""
import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
LOG = ("   Compiling ariamcpkit\n"
       "test dreaming::dreaming_pump_emits_think_events ... FAILED\n"
       + "test dreaming::passes ... ok\n" * 500 +
       "test intake::encode_intake_parity ... FAILED\n"
       "FAILED ZONES: AriaMcpKit GeniusLocusKit\n")
TEAM = SimpleNamespace()
SEED = tempfile.TemporaryDirectory(prefix="land-failing-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
(SEED_ROOT / "home" / "land-check-logs").mkdir(parents=True)
(SEED_ROOT / "home" / "land-check-logs" / ("c" * 40 + ".log")).write_text(LOG)


def environment(home: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_")) and key != "SSH_AUTH_SOCK"}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return env


loader = importlib.machinery.SourceFileLoader("cl_failing_integration", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, environment(SEED_ROOT / "home"), clear=True):
    loader.exec_module(cl)


def shell_ssh(log, calls):
    """Run the reader's actual shell command against a private copy of the module log seed."""
    def fake_ssh(a, cmd, timeout=None, input=None):
        calls.append(cmd)
        with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
            root = Path(folder) / "fixture"
            shutil.copytree(SEED_ROOT, root)
            home = root / "home"
            (home / "land-check-logs" / ("c" * 40 + ".log")).write_text(log)
            r = subprocess.run(["/bin/sh", "-c", cmd], capture_output=True, text=True, timeout=timeout,
                               env=environment(home))
        return SimpleNamespace(returncode=r.returncode, stdout=r.stdout, stderr=r.stderr)
    return fake_ssh


def rows(res, log, local=False, findings=()):
    calls = []
    with patch.object(cl, "ssh", shell_ssh(log, calls)), patch.object(cl, "all_findings", return_value=list(findings)):
        out = cl.validation_test_rows(TEAM, {"local": local, "host": "val"}, "c" * 40, res)
    return out, calls


def test_a_remote_failure_names_its_zones_and_tests_from_the_whole_log():
    out, calls = rows({"result": "fail", "tail": "error: test failed, to rerun pass `--lib`"}, LOG)
    assert [t["name"] for t in out] == ["AriaMcpKit", "GeniusLocusKit"], out
    assert out[0]["failing"] == ["dreaming::dreaming_pump_emits_think_events", "intake::encode_intake_parity"]
    assert len(calls) == 1 and "land-check-logs/" + "c" * 40 + ".log" in calls[0]


def test_failing_tests_alone_still_reach_the_suite_row():
    out, _ = rows({"result": "fail", "tail": ""}, "test a::b ... FAILED\n")
    assert out == [{"name": "suite", "result": "fail", "seconds": None, "failing": ["a::b"],
                    "log": "val:~/land-check-logs/" + "c" * 40 + ".log"}], out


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
