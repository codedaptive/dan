"""Doc-fix refuses code-read and crew documents while allowing ordinary documents."""
import importlib
import os
import subprocess
import sys

import pytest
from types import SimpleNamespace

setup = importlib.import_module("land-v55-setup")


cl = setup.load_entry("cl_doc_fix_code_read")
REC = {"tree": "/scratch/tree", "branch": "work", "wo": "wo-example", "tip": "reviewed"}


def facts_for(monkeypatch, paths, config):
    team = SimpleNamespace(c=lambda key, default=None: config.get(key, default))

    def git(tree, *args, **kwargs):
        if args[:2] == ("symbolic-ref", "-q"):
            return SimpleNamespace(stdout="refs/heads/work\n", returncode=0)
        if args[:2] == ("rev-parse", "-q"):
            return SimpleNamespace(stdout="", returncode=1)
        return SimpleNamespace(stdout="written\n", returncode=0)

    monkeypatch.setattr(cl, "git", git)
    monkeypatch.setattr(cl, "out", lambda *args: "reviewed")
    monkeypatch.setattr(cl, "diff_code_files", lambda *args: (paths, []))
    monkeypatch.setattr(cl, "diff_test_moves", lambda *args: ([], []))
    monkeypatch.setattr(cl, "outside_walls", lambda *args: [])
    return cl.doc_fix_facts(team, dict(REC), {})[1]


@pytest.mark.parametrize("path,config,code,crew,refused", [
    ("docs/design/SPEC-x.md", {}, [], ["docs/design/SPEC-x.md"], False),
    ("rules/global.md", {}, [], ["rules/global.md"], False),
    ("roles/zone-v55.md", {}, ["roles/zone-v55.md"], [], True),
    ("README.md", {}, [], None, False),
    ("docs/guide.md", {}, [], None, False),
    ("prompts/a.md", {"code_read_docs": ["prompts/"]}, ["prompts/a.md"], None, True),
    ("roles/a.md", {"code_read_docs": ["prompts/"]}, [], None, False),
], ids=["spec", "rules", "code-read", "readme", "guide", "configured", "replaced-default"])
def test_doc_fix_paths(monkeypatch, path, config, code, crew, refused):
    facts = facts_for(monkeypatch, [path], config)
    assert facts["code"] == code
    if crew is not None:
        assert facts["crew"] == crew
    refusal = cl.doc_fix_refusal(facts)
    if refused:
        assert refusal.startswith("wo-example: not comment- or doc-only")
        assert path in refusal
    else:
        assert refusal is None


def test_crew_docs_follow_detected_code_after_test_moves(monkeypatch):
    paths = ["src/a.py", "tests/moved.py", "docs/design/SPEC-x.md", "roles/a.md", "rules/global.md"]
    facts_for(monkeypatch, paths, {})
    monkeypatch.setattr(cl, "diff_code_files", lambda *args: (paths, ["src/a.py", "tests/moved.py"]))
    monkeypatch.setattr(cl, "diff_test_moves", lambda *args: ([{"path": "tests/moved.py", "group": "integration"}], ["src/a.py"]))
    facts = cl.doc_fix_facts(SimpleNamespace(c=lambda key, default=None: default), dict(REC), {})[1]
    assert facts["code"] == ["src/a.py", "roles/a.md"]
    assert facts["crew"] == ["docs/design/SPEC-x.md", "rules/global.md"]


@pytest.mark.parametrize(
    ("attributes", "expected"),
    [({"v55": True}, True), ({}, True), ({"v55": False}, False), ({"v55": 1}, False)],
    ids=["v55", "missing", "false", "truthy-non-bool"],
)
def test_doc_fix_facts_reports_v55_unless_false_or_non_bool(monkeypatch, attributes, expected):
    facts_for(monkeypatch, [], {})
    team = SimpleNamespace(c=lambda key, default=None: default, **attributes)
    facts = cl.doc_fix_facts(team, dict(REC), {})[1]
    assert facts.get("v55") is expected


def test_doc_fix_commit_refuses_crew_only_change(monkeypatch, tmp_path, capsys):
    rec = {"tree": str(tmp_path), "tip": "t", "branch": "b", "wo": "wo-example"}
    facts = {"wo": "wo-example", "branch": "b", "on_branch": True, "head": "t", "tip": "t",
             "changed": ["docs/design/SPEC-x.md"], "outside": [], "code": [],
             "crew": ["docs/design/SPEC-x.md"], "moves": [], "unit_moves": []}
    monkeypatch.setattr(cl, "doc_fix_facts", lambda *args: ("tree", facts))
    monkeypatch.setattr(cl, "out", lambda *args: "index")
    monkeypatch.setattr(cl, "git", lambda *args, **kwargs: None)
    with pytest.raises(SystemExit):
        cl.doc_fix_commit(SimpleNamespace(), rec, "msg")
    assert "does not go back" in capsys.readouterr().err


def test_doc_fix_commit_reports_code_before_crew_and_all_uncommitted(monkeypatch, tmp_path, capsys):
    rec = {"tree": str(tmp_path), "tip": "t", "branch": "b", "wo": "wo-example"}
    facts = {"wo": "wo-example", "branch": "b", "on_branch": True, "head": "t", "tip": "t",
             "changed": ["docs/design/SPEC-x.md", "src/a.py", "zone/docs/INTERFACE.md"],
             "outside": [], "code": ["src/a.py"], "crew": ["docs/design/SPEC-x.md"],
             "moves": [], "unit_moves": []}
    monkeypatch.setattr(cl, "doc_fix_facts", lambda *args: ("tree", facts))
    monkeypatch.setattr(cl, "out", lambda *args: "index")
    monkeypatch.setattr(cl, "git", lambda *args, **kwargs: None)
    with pytest.raises(SystemExit):
        cl.doc_fix_commit(SimpleNamespace(), rec, "msg")
    reason = capsys.readouterr().err
    code_text = "not comment- or doc-only (D412 reads these as code; file them as findings):\n  src/a.py"
    crew_text = "files left uncommitted:\n  docs/design/SPEC-x.md\n  src/a.py\n  zone/docs/INTERFACE.md"
    assert code_text in reason
    assert crew_text in reason
    assert reason.index(code_text) < reason.index(crew_text)
    assert "Kong: revert the spec or rule edits (never yours to fix) and run doc-fix again for the rest." in reason


@pytest.mark.parametrize("old,new", [("value = 2\n", "value = 3\n")], ids=["racy-same-size-code"])
def test_doc_fix_commit_refuses_racy_code(monkeypatch, tmp_path, capsys, old, new):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-b", "work")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    git("config", "core.trustctime", "false")
    code = tmp_path / "app.py"
    doc = tmp_path / "README.md"
    code.write_text(old)
    doc.write_text("before\n")
    second = 1700000000
    os.utime(code, (second, second))
    git("add", "-A")
    git("commit", "-m", "base")
    tip = git("rev-parse", "HEAD")
    index = tmp_path / ".git" / "index"
    os.utime(index, (second, second))
    code.write_text(new)
    os.utime(code, (second, second))
    doc.write_text("after\n")
    index_before = index.read_bytes()
    copyfile = cl.shutil.copyfile

    def copy_later(src, dst, *args, **kwargs):
        result = copyfile(src, dst, *args, **kwargs)
        os.utime(dst, (second + 1, second + 1))
        return result

    monkeypatch.setattr(cl.shutil, "copyfile", copy_later)
    team = SimpleNamespace(c=lambda key, default=None: default)
    rec = {"tree": str(tmp_path), "tip": tip, "branch": "work", "wo": "wo-example", "zone": "orc"}
    try:
        cl.doc_fix_commit(team, rec, "doc fix")
    except SystemExit:
        pass
    assert "not comment- or doc-only" in capsys.readouterr().err
    assert code.read_text() == new
    assert doc.read_text() == "after\n"
    assert index.read_bytes() == index_before
    assert git("rev-parse", "HEAD") == tip


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
