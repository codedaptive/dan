"""Puts the repo's share/ on sys.path once, so the pytest files here import share modules by name.

It also holds the fixtures the pytest files here share; none of them is autouse.

It holds the `fixture` fixture that test_codeteam_queue_batch.py and test_codeteam_batch_queue_skipped.py use,
and passes 150 lines because it is this folder's one setup file (small-files rule 4).

The hyphenated scripts here run as `python3 FILE`, never load this file, and set up their own imports; jin.toml
runs the ones that define test_ functions and have no `__main__` or top-level exit through pytest, which does load it.
"""
import contextlib
import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

SHARE = str(Path(__file__).resolve().parents[2] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)


@pytest.fixture
def fake_land():
    """Returns a function that builds a fake land module whose land_entry is a Mock with the given side effect."""
    def build(land_entry=None):
        return SimpleNamespace(Lock=lambda team_: contextlib.nullcontext(), entry_members=lambda e: e["tips"],
                               land_entry=Mock(side_effect=land_entry), CONFLICT=2)
    return build


@pytest.fixture
def queued_entry(tmp_path):
    """Returns a function that writes an entry as JSON to tmp_path/name and returns that path."""
    def write(name, entry):
        path = tmp_path / name
        path.write_text(json.dumps(entry))
        return path
    return write


@pytest.fixture
def fake_queue():
    """Returns FakeQueue: a build queue over a job list that records each update and rejects the given tickets."""
    return FakeQueue


class FakeQueue:
    def __init__(self, jobs, rejected=()):
        self.jobs = jobs
        self.rejected = rejected
        self.calls = []

    def all(self):
        return self.jobs

    def update(self, ticket, change, expect=None):
        self.calls.append((ticket, change, expect))
        return None if ticket in self.rejected else {"ticket": ticket, **change}


@pytest.fixture
def ccwuji_request(tmp_path):
    """Returns (root, manifest): a ccwuji request folder <tmp>/team/wo/z/request-42 whose .git file names a git dir and
    whose land record exists but is not JSON (widen_state is not None and reads no git), and a ccwuji team manifest."""
    root = tmp_path / "team" / "wo" / "z" / "request-42"
    root.mkdir(parents=True)
    (root / ".git").write_text("gitdir: ../../../../gitdirs/request-42\n")
    land = tmp_path / "team" / "land" / "wo" / "request-42.json"
    land.parent.mkdir(parents=True)
    land.write_text("invalid json")
    manifest = tmp_path / "m" / "team.toml"
    manifest.parent.mkdir()
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    return root, manifest


@pytest.fixture
def finished():
    """Returns a function that builds a finished-process result (returncode 0, empty stdout and stderr by default)."""
    def build(returncode=0, stdout="", stderr=""):
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
    return build


class CheckoutFailed(Exception):
    def __init__(self, M, error):
        super().__init__(error)
        self.M = M
        self.error = error


def fake_batch_tree(base, entries, merge_one, conflict):
    kept = []
    for key, members in entries:
        previous = base
        for wo, tip in members:
            base, files = merge_one(base, wo, tip)
            if base is None:
                conflict(key, files, wo)
                base = previous
                break
        else:
            kept.append(key)
    return base, kept


@pytest.fixture
def fixture(tmp_path):
    queue = tmp_path / "queue"
    queue.mkdir()
    paths = [queue / "01.json", queue / "02.json"]
    entries = [
        {"wo": "a", "wos": ["a", "a2"], "tip": "ta", "tips": [["a", "ta"], ["a2", "ta2"]],
         "base": "base", "zones": ["A"], "files": ["src/a", "shared"], "integration": "owed", "review": "land"},
        {"wo": "b", "wos": ["b"], "tip": "tb", "base": "base", "zones": ["B"],
         "files": ["shared", "src/b"], "integration": "owed", "review": "land"},
    ]
    for path, entry in zip(paths, entries):
        path.write_text(json.dumps(entry))
    records = {wo: {"wo": wo, "zone": zone, "queued": "now", "stage2": []}
               for wo, zone in (("a", "A"), ("a2", "A"), ("b", "B"))}
    saves, landed, runs = [], [], []
    state = {"checkout": None, "fail": None, "conflict": None, "compile_fail": False, "skip": None, "text": "src/b.py:7: AssertionError"}
    tree = tmp_path / "itest"
    (tree / "src").mkdir(parents=True)
    (tree / "src/b.py").write_text("line\n" * 7)
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path / "repo", landing="landing", integration="integration",
                           manifest=tmp_path / "team.toml", v55=False,
                           wo=lambda wo: records[wo], save_wo=lambda rec: saves.append(copy.deepcopy(rec)),
                           notify=Mock(), log=Mock())

    def out(repo, *args):
        assert repo == team.repo
        if args == ("rev-parse", "refs/heads/integration"):
            return "integ"
        if args[:2] == ("diff", "-U0"):
            return {"integ...ta": '--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n+x\n',
                    "integ...ta2": '--- a/a2.py\n+++ b/a2.py\n@@ -1 +1 @@\n+x\n',
                    "integ...tb": '--- a/src/b.py\n+++ b/src/b.py\n@@ -7 +7 @@\n+x\n',
                    "integ...tc": '--- a/src/c.py\n+++ b/src/c.py\n@@ -1 +1 @@\n+x\n'}[args[2]]
        raise AssertionError(args)

    def checkout(team_, commit):
        assert team_ is team
        state["checkout"] = commit
        return tmp_path / "itest"

    def merge(team_, base, current, rec, tip):
        if state["conflict"] and rec["wo"] == state["conflict"][0]:
            return None, state["conflict"][1]
        return current + "+" + tip, []

    def steps(team_, tree, zones, files):
        runs.append((state["checkout"], set(zones), set(files)))
        return [("compile A", "compile")], [("tests A", "test")]

    def results(tree, steps_, env, **kwargs):
        group = kwargs.get("group")
        return [{"name": name, "outcome": "SKIPPED" if group == state["skip"] else "FAIL" if
                 (group == "compile" and state["compile_fail"]) or
                 (group == "integration" and state["fail"] and state["fail"] in state["checkout"].split("+"))
                 else "PASS", "seconds": 1,
                 "group": group, "text": state["text"]} for name, _ in steps_]

    def keep_logs(team_, commit, rows):
        for row in rows:
            row.pop("text", None)
            if row["outcome"] == "FAIL":
                row.update(failing=["test_failure"], log="/logs/failure.log")

    def stage_record(rows, group=None):
        return [{"step": row["name"], "result": row["outcome"].lower(), "seconds": 1, "group": group}
                for row in rows]

    def land_entry(team_, path):
        entry = json.loads(path.read_text())
        landed.append((entry["wo"], copy.deepcopy(saves)))
        path.unlink()
        return 0

    def send_back(wos, landing, commit, rows, frames):
        failures = [row for row in rows if row["outcome"] == "FAIL"]
        return " ".join([*wos, landing, commit[:10], str(frames)] +
                        [f"{r['name']} {r['failing'][0]} {r['log']}" for r in failures])

    def recheck_at(lock, checkout_, run, failure, failed):
        with lock:
            try:
                tree = checkout_()
            except failure as exc:
                return failed(exc)
            return run(tree)

    land = SimpleNamespace(
        Lock=lambda *args: contextlib.nullcontext(), itest_lock=lambda *args: contextlib.nullcontext(),
        itest_checkout=Mock(side_effect=checkout), CheckoutFailed=CheckoutFailed, recheck_at=recheck_at,
        recheck_steps=Mock(side_effect=steps), step_results=Mock(side_effect=results),
        keep_recheck_logs=Mock(side_effect=keep_logs), team_env=Mock(return_value={}),
        stage2_record=Mock(side_effect=stage_record), slow_tests_flag=Mock(return_value={"total_s": 901}),
        report_slow_tests=Mock(), test_run_s=Mock(return_value=1000.0),
        is_test_step=Mock(), step_run_seconds=Mock(),
        merge_landing_member=Mock(side_effect=merge), landing_conflict=Mock(),
        conflicting_landings=Mock(return_value=["prior"]), land_entry=Mock(side_effect=land_entry),
        out=Mock(side_effect=out), now=Mock(return_value="finished"),
        zone_session=lambda team_, zone: "Coord-" + zone,
        stage_admit=lambda *args, **kwargs: contextlib.nullcontext(),
        CONFLICT=2, REFUSED=5,
        keep_stage2_records=Mock(side_effect=lambda folder, key, rows: [dict(row, kept=key) for row in rows]),
        failing_test_names=Mock(return_value=["test_failure"]),
        batch_tree=fake_batch_tree, integration_send_back=Mock(side_effect=send_back),
        entry_members=lambda e: [(w, t) for w, t in e["tips"]] if "tips" in e else [(e["wo"], e["tip"])])
    return SimpleNamespace(team=team, land=land, paths=paths, records=records, saves=saves,
                           landed=landed, runs=runs, state=state)
