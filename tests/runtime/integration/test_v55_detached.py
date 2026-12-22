# codechi:test zit
"""Open detached work orders still count as checked out."""
import json
from pathlib import Path

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.runtime.detached import detached_wo_branches


def records(files, d, *names):
    """One open record per name in d, its tree d/wo/<name> and its branch wo/z/<name>."""
    for name in names:
        files.write_text(d / f"{name}.json", json.dumps({"wo": name, "tree": str(d / "wo" / name), "branch": f"wo/z/{name}"}))


def detached(d, name):
    return [f"worktree {d / 'wo' / name}", "HEAD 0123abcd", "detached"]


def on_branch(d, name):
    return [f"worktree {d / 'wo' / name}", "HEAD 0123abcd", f"branch refs/heads/wo/z/{name}"]


def test_detached_wo_branches():
    rows = [
        ("open-detached", ("w1", "w2"), "open", {"wo/z/w1"}),
        ("landed-retired", ("w1", "w2"), "landed-retired", set()),
        ("landed-record", (), "landed-record", set()),
        ("unreadable", ("w1",), "unreadable", {"wo/z/w1"}),
        ("other-tree", ("w1",), "other-tree", set()),
    ]
    for case, open_names, scenario, expected in rows:
        d = Path("/work")
        files = FakeFiles(d, clock=FakeClock())
        records(files, d, *open_names)
        if scenario == "open":
            lines = ["worktree /repo", "branch refs/heads/main", *detached(d, "w1"), *on_branch(d, "w2")]
        elif scenario == "landed-retired":
            files.write_text(d / "w1.landed.json", "{}")
            files.write_text(d / "w2.retired.json", "{}")
            lines = [*detached(d, "w1"), *detached(d, "w2")]
        elif scenario == "landed-record":
            files.write_text(d / "w1.landed.json", json.dumps({"tree": str(d / "wo" / "w1"), "branch": "wo/z/w1"}))
            lines = detached(d, "w1")
        elif scenario == "unreadable":
            files.write_text(d / "w2.json", "not json")
            lines = [*detached(d, "w1"), *detached(d, "w2")]
        else:
            lines = ["worktree /elsewhere/itest", "HEAD 0123abcd", "detached"]
        assert detached_wo_branches(files, d, lines) == expected, case
