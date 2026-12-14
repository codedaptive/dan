"""Exercise the command bindings installed before land executes its shared fragments."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.proc import FakeProc
from dan.model.process import Result


def test_landing_command_bindings(tmp_path, monkeypatch, shared_files):
    proc = FakeProc(shared_files.clock, files=shared_files)
    source, dest = tmp_path / "land/itest", tmp_path / "dest"
    for tree in (source, dest):
        shared_files.ensure_folder(tree / ".git")
    shared_files.write(source / ".git/codeteam-prepared", "prepared")
    shared_files.write(source / "a.py", "")

    def git(call):
        match call.argv:
            case ("git", "-C", tree, "rev-parse", "--path-format=absolute", "--git-dir"):
                return 0, Result(0, str(Path(tree) / ".git").encode() + b"\n")
            case ("git", "-C", _, "rev-parse", "-q", "--verify", "refs/heads/topic"):
                return 0, Result(0, b"work\n")
            case ("git", "-C", _, "rev-list", "--no-merges", "HEAD", "^landing"):
                return 0, Result(0, b"work\nparent\n")
            case ("git", "show", "base:Cargo.lock" | "HEAD:Cargo.lock"):
                assert call.cwd == str(source)
                return 0, Result(1)
            case _:
                raise AssertionError(call.argv)

    def graph(call):
        verb = call.argv[1]
        if verb == "blast":
            return 0, Result(0, b'{"seeds": []}\r\n')
        assert verb in ("callees", "callers")
        data = {verb: [{"filePath": "a.py"}], "total": 1, "truncated": False, "definitions": []}
        return 0, Result(0, json.dumps(data).encode())

    proc.programs.update(git=git, ccting=graph)
    monkeypatch.setattr("dan.adapters.proc.ProcAdapter.run", proc.run)
    monkeypatch.setattr("dan.adapters.files.LocalFiles", lambda: shared_files)
    monkeypatch.setattr("shutil.copy", shared_files.copy_metadata_and_bytes)
    monkeypatch.setattr("dan.program.tools.find_tool", lambda name: (name, ("PATH", "")))
    land = importlib.import_module("land-v55-setup").load_entry("land_share_commands")
    assert land.lane_branch_head(source, "topic") == "work"
    assert land.unlanded_commits(str(source), "landing") == ["work", "parent"]
    assert land.unscoped_reach(source, "Cargo.lock", "base", (".md",), set) is None
    record = {"wo": "topic", "tree": str(source)}
    assert land.carried_check(SimpleNamespace(landing="landing"), [record], lambda team: [], None) is None
    assert land.interface_blast("ccting", str(source), "base") == ({"seeds": []}, None)
    seed = {"name": "run", "path": "a.py"}
    assert land.seed_zones("ccting", str(source), seed, lambda path: "other", "own") == (["other"], {})
    assert land.batch_callees(source, ["test_run"]) == ([["a.py", None]], [])
    with land.itest_lock(source.parent):
        assert not land.warm_itest(tmp_path, dest, lambda *_: None)
    assert land.warm_itest(tmp_path, dest, lambda *_: None)
    assert shared_files.read_text(dest / ".git/codeteam-prepared") == "prepared"
