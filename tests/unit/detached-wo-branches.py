#!/opt/homebrew/bin/python3 -u
"""share/codeteam_detached_wo_branches.py: an open work order's branch counts as checked out while the landing tool
has its tree on a detached HEAD (Orc-Tessera #4346, D482). Records are files in a temp folder; no git runs."""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("codeteam_detached_wo_branches",
                                              ROOT / "share" / "codeteam_detached_wo_branches.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def records(d, *names):
    """One open record per name in d, its tree d/wo/<name> and its branch wo/z/<name>."""
    for name in names:
        (d / f"{name}.json").write_text(json.dumps({"wo": name, "tree": str(d / "wo" / name), "branch": f"wo/z/{name}"}))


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
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            records(d, *open_names)
            if scenario == "open":
                lines = ["worktree /repo", "branch refs/heads/main", *detached(d, "w1"), *on_branch(d, "w2")]
            elif scenario == "landed-retired":
                (d / "w1.landed.json").write_text("{}")
                (d / "w2.retired.json").write_text("{}")
                lines = [*detached(d, "w1"), *detached(d, "w2")]
            elif scenario == "landed-record":
                (d / "w1.landed.json").write_text(json.dumps({"tree": str(d / "wo" / "w1"), "branch": "wo/z/w1"}))
                lines = detached(d, "w1")
            elif scenario == "unreadable":
                (d / "w2.json").write_text("not json")
                lines = [*detached(d, "w1"), *detached(d, "w2")]
            else:
                lines = ["worktree /elsewhere/itest", "HEAD 0123abcd", "detached"]
            assert module.detached_wo_branches(d, lines) == expected, case


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("all passed")
