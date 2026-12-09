"""g7-run refreshes ccjin steps and records the failed step names on the waiting landing."""
import importlib
import json
import os
import sys
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_g7_run")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

SAVED = [{"step": "zone-tool land", "command": "zone-tool job --key k"}]
CCJIN = [{"step": "compile land (bin)", "command": "codeteam-land m g7-check land=bin"},
         {"step": "ccjin land", "command": "ccjin run land"}]
MEMBERS = [{"change_id": "A", "commit": "CA", "changed": ["a.py", "shared.py"], "no_build": "comment-only"},
           {"change_id": "B", "commit": "CB", "changed": ["b.py", "shared.py"]}]


class _Steps(list):
    def __init__(self, steps, no_checks):
        super().__init__(steps)
        self.no_checks = no_checks


# (root_files, record on disk, paths g7_commands gets, steps run, record after, concurrent)
ROWS = {
    "single-ccjin": (
        ["jin.toml"], {"base": "BASE", "changed": ["a.py", "b.py"], "g7": SAVED},
        ["a.py", "b.py"], [("compile land (bin)", "codeteam-land m g7-check land=bin"), ("ccjin land", "ccjin run land")],
        {"base": "BASE", "changed": ["a.py", "b.py"], "g7": CCJIN, "g7_no_checks": ["docs"], "g7_failed": [], "g7_failures": [], "g7_started": "START"}, False),
    "batch-ccjin": (
        ["jin.toml"], {"base": "BASE", "changed": ["a.py", "shared.py", "b.py"], "batch": MEMBERS, "g7": SAVED},
        ["shared.py", "b.py"], [("compile land (bin)", "codeteam-land m g7-check land=bin"), ("ccjin land", "ccjin run land")],
        {"base": "BASE", "changed": ["a.py", "shared.py", "b.py"], "batch": MEMBERS, "g7": CCJIN,
         "g7_no_checks": ["docs"], "g7_failed": [], "g7_failures": [], "g7_started": "START"}, False),
    "single-zone-tool": (
        [], {"base": "BASE", "changed": ["a.py", "b.py"], "g7": SAVED},
        None, [("zone-tool land", "zone-tool job --key k")],
        {"base": "BASE", "changed": ["a.py", "b.py"], "g7": SAVED, "g7_failed": [], "g7_failures": [], "g7_started": "START"}, True),
}


@pytest.mark.parametrize("row", ROWS)
def test_g7_run_steps(tmp_path, monkeypatch, row):
    root_files, record, paths, run, after, concurrent = ROWS[row]
    (tmp_path / "team.toml").write_text(
        f'repo = "{tmp_path / "repo"}"\nworktree_root = "{tmp_path / "work"}"\n'
        f'[land]\nv55 = true\nroot_files = {json.dumps(root_files)}\n')
    team = cl.Team(str(tmp_path / "team.toml"), create=True)
    path = team.dir / cl.LANDING_FILE
    path.write_text(json.dumps(record))
    asked, ran, concurrency, started = [], [], [], []

    def g7_commands(team_, folder, base, changed):
        asked.append((team_, folder, base, changed))
        return _Steps(CCJIN, ["docs"])

    def step_results(folder, steps, env, *, concurrent, on_result, keep_text):
        concurrency.append(concurrent)
        started.append(json.loads(path.read_text()).get("g7_started"))
        ran.extend(steps)
        return [{"outcome": "PASS"} for _ in steps]

    monkeypatch.setattr(cl, "now", lambda: "START")
    monkeypatch.setattr(cl, "g7_commands", g7_commands)
    monkeypatch.setattr(cl, "step_results", step_results)
    monkeypatch.setattr(cl, "team_env", lambda team_, group: {})
    with pytest.raises(SystemExit) as exit_:
        cl.cmd_g7_run(team, SimpleNamespace())
    assert exit_.value.code == 0
    assert asked == ([] if paths is None else [(team, (tmp_path / "work").resolve() / "jj-integration", "BASE", paths)])
    assert ran == run
    assert started == ["START"]
    assert json.loads(path.read_text()) == after
    assert concurrency == [concurrent]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
