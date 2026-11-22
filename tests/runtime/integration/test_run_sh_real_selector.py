"""Exercise selector wiring through the real shell suite."""
import ast
import os
from pathlib import Path
import re
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]


def _selector_env(selector, extra_env=None):
    env = os.environ.copy()
    env.pop("CODETEAM_RIT_SELECTOR", None)
    env.pop("CODETEAM_TEST_GROUP", None)
    env.update(extra_env or {})
    env["CODETEAM_RIT_SELECTOR"] = selector
    return env


def _run_with_selector(selector, extra_env=None):
    return subprocess.run(
        ["bash", str(ROOT / "tests" / "run.sh")],
        env=_selector_env(selector, extra_env), capture_output=True, text=True, timeout=1800,
    )


@pytest.mark.parametrize(
    "selector", ["zzz_nomatch_", "rit_"], ids=["no-match", "landing-rit-selector"]
)
def test_real_run_sh_selector_picking_no_case_exits_before_setup(selector):
    """A selector picking no case exits before the shell suite's setup."""
    result = _run_with_selector(selector)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        f"run.sh: CODETEAM_RIT_SELECTOR={selector} picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]


# picks() uses a literal word-start substring; "a lane" selects six cases, from
# the "session link in a lane folder" check (which needs the "init" step) through
# the deep "R-2: a lane's PUSHED goes to the orchestrator" check to the
# "a General message for all does not reach a lane" check, without selecting
# the sentinel bodies.
SELECTOR = "a lane"
EXPECTED_PASS_LINES = [
    "  PASS session link in a lane folder",
    "  PASS a lane can own several paths",
    "  PASS lane cap: a lane with unread mail is never swapped out",
    "  PASS push-up tells a lane that awaits the feature",
    "  PASS R-2: a lane's PUSHED goes to the orchestrator",
    "  PASS a General message for all does not reach a lane",
]


@pytest.fixture(scope="module")
def shared_run_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("shared-selector")


@pytest.fixture(scope="module")
def shared_run_env(shared_run_dir):
    # Selector ZITs must stay in cli: zone-guard imports the zone owns reader.
    (shared_run_dir / "usercustomize.py").write_text('''import importlib.machinery
import os
import sys
with open(os.environ["CASE_PY_LOG"], "a") as log:
    log.write(repr(sys.orig_argv) + "\\n")

class OwnsOriginFinder:
    def find_spec(self, fullname, path, target=None):
        if fullname != "lane_own_owns":
            return None
        try:
            spec = importlib.machinery.PathFinder.find_spec(fullname, path)
            origin = spec.origin if spec and spec.origin else "<unresolved>"
        except Exception:
            origin = "<unresolved>"
        try:
            fd = os.open(os.environ["CASE_OWNS_LOG"], os.O_WRONLY | os.O_APPEND)
            with os.fdopen(fd, "a") as log:
                log.write(origin + "\\n")
        except Exception:
            try:
                os.unlink(os.environ["CASE_OWNS_LOG"])
            except Exception:
                pass
        return None

sys.meta_path.insert(0, OwnsOriginFinder())
''')
    # cli's stand-in for zone's owns reader keeps these ZITs inside cli (rule 11).
    # zone-guard appends its share/ after PYTHONPATH, so this first entry wins. It ignores team_json and answers
    # CODETEAM_OWNS with empties dropped. In run.sh's walls-table rows the real reader would read $R/team/team.json,
    # whose owns (the manifest's) those rows' CODETEAM_OWNS repeat, so the guard's verdicts there are the same.
    (shared_run_dir / "lane_own_owns.py").write_text('''def lane_own_owns(team_json, lane, fallback):
    return tuple(entry for entry in fallback if entry)
''')
    def make_env(log_dir):
        (log_dir / "owns-origins.log").touch()
        pythonpath = str(shared_run_dir)
        if os.environ.get("PYTHONPATH"):
            pythonpath += os.pathsep + os.environ["PYTHONPATH"]
        return {
            "PYTHONPATH": pythonpath,
            "CASE_PY_LOG": str(log_dir / "python-starts.log"),
            "CASE_OWNS_LOG": str(log_dir / "owns-origins.log"),
        }

    return make_env


@pytest.fixture(scope="module")
def shared_run(shared_run_dir, shared_run_env):
    result = _run_with_selector(SELECTOR, shared_run_env(shared_run_dir))
    starts = [ast.literal_eval(line) for line in (shared_run_dir / "python-starts.log").read_text().splitlines()]
    return result, starts


# The guard's imports must resolve to cli's fake, not zone's owns reader.
def test_real_run_sh_shared_run_loads_no_real_owns_reader(shared_run, shared_run_dir):
    origins = (shared_run_dir / "owns-origins.log").read_text().splitlines()
    assert origins, "zone-guard never loaded lane_own_owns"
    expected = (shared_run_dir / "lane_own_owns.py").resolve()
    offending = [origin for origin in origins if Path(origin).resolve() != expected]
    assert not offending, f"lane_own_owns loaded from unexpected origins: {offending}"


def test_real_run_sh_shared_run_only_named_cases_are_reported(shared_run):
    result, _ = shared_run
    lines = result.stdout.splitlines()
    assert result.returncode == 0, result.stdout + result.stderr
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == EXPECTED_PASS_LINES
    assert lines[-1] == "== 6 passed, 0 failed"


def test_real_run_sh_concurrent_selectors_both_succeed(tmp_path, shared_run_env):
    processes = []
    for name in ("first", "second"):
        log_dir = tmp_path / name
        log_dir.mkdir()
        processes.append(subprocess.Popen(
            ["bash", str(ROOT / "tests" / "run.sh")],
            env=_selector_env(SELECTOR, shared_run_env(log_dir)),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        ))

    results = [(process, *process.communicate(timeout=1800)) for process in processes]
    for process, stdout, stderr in results:
        lines = stdout.splitlines()
        assert process.returncode == 0, stdout + stderr
        assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == EXPECTED_PASS_LINES
        assert lines[-1] == "== 6 passed, 0 failed"


def test_real_run_sh_shared_run_selector_decision_and_setup(shared_run):
    result, starts = shared_run
    assert "run.sh: CODETEAM_RIT_SELECTOR=a lane: only the cases it names run, with the setup steps" in result.stdout.splitlines()
    assert any(any(arg.endswith("/picks_a_case.py") for arg in argv) for argv in starts)


def test_real_run_sh_shared_run_unpicked_bodies_do_not_start(shared_run):
    _, starts = shared_run
    # These match bodies of checks "a lane" does not pick (run.sh's gitpath
    # "git's PATH" checks, the api_error_stall checks, the "patrol: a past-queued
    # row ..." check, "repo name comes from origin, not the folder"); this holds
    # only while no picked case runs those bodies.
    unpicked_bodies = [
        name for name, ran in [
            ("gitpath", any("/usr/bin:/bin" in argv and any("ct._git_env()" in arg for arg in argv)
                            for argv in starts)),
            ("patrol", any(any("assert active==['fresh-req']" in arg for arg in argv) for argv in starts)),
            ("api_error_stall", any(any("apierr.jsonl') is None" in arg for arg in argv) for argv in starts)),
            ("name_of", any("renamed-folder" in argv and any(arg.endswith("/tests/runtime/name_of.py") for arg in argv)
                            for argv in starts)),
        ] if ran
    ]
    assert unpicked_bodies == []
