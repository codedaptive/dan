# codechi:test zit
import json
from pathlib import Path

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.layout_write_refusal import layout_write_refusal
from dan.testing.hooks import hook_inputs


LAYOUT = '''top = ["zone", "other", "layout.toml", ".gitignore"]
[[root]]
path = "zone"
sources = ["*.json", "**/*.py"]
'''


def setup_tree(tree, layout=LAYOUT, tracked=False):
    if tracked:
        tree.git.working(tree.repo).files["zone/old.txt"] = b"base\n"
        tree.base = tree.commit(tree.repo, "base with drift")
        tree.git.reset(tree.work, tree.base)
        tree.link(tree.root, "request")
    if layout is not None:
        tree.put(tree.root / "layout.toml", layout)


@pytest.mark.parametrize("tool,key,rel,rule,allowed", [
    pytest.param("Write", "file_path", "zone/notes.txt", "(rule root)", "sources: *.json, **/*.py", id="write"),
    pytest.param("MultiEdit", "file_path", "zone/notes.txt", "(rule root)", "sources: *.json, **/*.py", id="multi-edit"),
    pytest.param("Edit", "file_path", "zone/notes.txt", "(rule root)", "sources: *.json, **/*.py", id="edit"),
    pytest.param("NotebookEdit", "notebook_path", "zone/notes.txt", "(rule root)", "sources: *.json, **/*.py", id="notebook-edit"),
    pytest.param("Write", "file_path", "Cargo.lock", "(rule top)", "zone, other, layout.toml, .gitignore", id="top-level"),
])
def test_pretool_refuses_new_outside_layout(request_tree, tool, key, rel, rule, allowed):
    tree = request_tree
    setup_tree(tree)
    result = tree.event("pretool", {"tool_name": tool, "tool_input": {key: str(tree.root / rel)},
                                    "cwd": str(tree.root)})
    assert result.returncode == 2
    assert result.stderr.startswith(f"Zone guard: {tool} of")
    assert "You work for" not in result.stderr
    assert "is outside zone" not in result.stderr
    assert result.stderr.count(rel) == 1
    assert rule in result.stderr
    assert allowed in result.stderr
    if rule == "(rule root)":
        assert "zone may hold" in result.stderr


@pytest.mark.parametrize("case,rel", [
    ("existing", "zone/old.txt"), ("held-at-base", "zone/old.txt"), ("inside", "zone/new.json"),
    ("ignored", "zone/ignored.txt"), ("no-layout", "zone/notes.txt"),
])
def test_pretool_allows_layout_exceptions(request_tree, case, rel):
    tree = request_tree
    setup_tree(tree, layout=None if case == "no-layout" else LAYOUT, tracked=case in ("existing", "held-at-base"))
    if case == "held-at-base":
        tree.files.remove(tree.root / rel)
        del tree.git.working(tree.work).files[rel]
    if case == "ignored":
        tree.change(".gitignore", "zone/ignored.txt\n")
    result = tree.event("pretool", {"tool_name": "Edit" if case == "existing" else "Write",
                                    "tool_input": {"file_path": str(tree.root / rel)}, "cwd": str(tree.root)})
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.mark.parametrize("record", [
    pytest.param('{"kind":"request","zone":"zone","base":"BASE"}', id="plain-repo-record-ignored"),
])
def test_layout_write_refusal(request_tree, record):
    tree = request_tree
    root = Path(tree.repo)
    tree.git.create_branch(tree.repo, "plain", tree.base)
    tree.git.checkout(tree.repo, "plain")
    tree.git.working(tree.repo).files["zone/old.txt"] = b"held at HEAD\n"
    tree.commit(tree.repo, "add file")
    tree.put(root / "layout.toml", LAYOUT)
    tree.put(root / ".git/wuji-folder.json", record.replace("BASE", tree.base))
    inputs = hook_inputs(tree.env, cwd=tree.repo)
    inputs["ports"] = tree.ports
    assert layout_write_refusal(Session(**inputs), str(root / "zone/old.txt"), root) is None


@pytest.mark.parametrize("layout", [pytest.param("[invalid", id="invalid-toml"),
                                    pytest.param('unknown = "value"\n', id="unknown-key")])
def test_invalid_layout_fails_open(request_tree, layout):
    tree = request_tree
    setup_tree(tree, layout)
    path = tree.root / "zone/notes.txt"
    write = {"tool_name": "Write", "tool_input": {"file_path": str(path)}, "cwd": str(tree.root)}
    pre = tree.event("pretool", write)
    assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    bash = {"tool_name": "Bash", "tool_input": {"command": "python3 /home/write.py"},
            "cwd": str(tree.root), "tool_use_id": "invalid-layout"}
    before = tree.event("pretool", bash)
    assert (before.returncode, before.stdout, before.stderr) == (0, "", "")
    tree.change("zone/notes.txt", "new\n")
    after = tree.event("context", bash)
    assert (after.returncode, after.stdout, after.stderr) == (0, "", "")
    assert tree.files.read_text(path) == "new\n"


@pytest.mark.parametrize("case", ["outside", "tracked", "inside", "untracked-before", "no-layout"])
def test_shell_writes_follow_layout(request_tree, case):
    tree = request_tree
    setup_tree(tree, layout=None if case == "no-layout" else LAYOUT, tracked=case == "tracked")
    rel = {"outside": "zone/notes.txt", "tracked": "zone/old.txt", "inside": "zone/new.json",
           "untracked-before": "zone/drift.txt", "no-layout": "zone/notes.txt"}[case]
    if case == "untracked-before":
        tree.change(rel, "before\n")
    payload = {"tool_name": "Bash", "tool_input": {"command": "python3 /home/write.py"},
               "cwd": str(tree.root), "tool_use_id": "call-1"}
    record = tree.team / "workcrews/zone/ledger/shell-writes/call-1.json"
    quarantine = record.parent / "quarantine/call-1"
    pre = tree.event("pretool", payload)
    assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    assert tree.files.exists(record)
    tree.change(rel, "call changed\n")
    result = tree.event("context", payload)
    assert (result.returncode, result.stderr) == (0, "")
    if case != "outside":
        assert result.stdout == ""
        assert tree.files.read_text(tree.root / rel) == "call changed\n"
        return
    assert result.stdout
    output = json.loads(result.stdout)
    assert output["decision"] == "block"
    assert output["reason"].count("zone/notes.txt") == 1
    assert "(rule root)" in output["reason"]
    assert "zone may hold" in output["reason"]
    assert "sources: *.json, **/*.py" in output["reason"]
    assert not tree.files.exists(tree.root / rel)
    assert tree.files.read_text(quarantine / rel) == "call changed\n"


@pytest.mark.parametrize("tool,seat,layout,expected", [
    pytest.param("Write", "zone", LAYOUT, 2, id="floor-write"),
    pytest.param("Edit", "zone", LAYOUT, 2, id="floor-edit"),
    pytest.param("Write", "zone", None, 2, id="floor-create"),
    pytest.param("Write", "Docs", LAYOUT, 2, id="docs-write"),
    pytest.param("Write", "Designer", LAYOUT, 0, id="designer-write"),
    pytest.param("Bash", "Docs", LAYOUT, 2, id="docs-unresolved"),
    pytest.param("Bash", "Docs", None, 0, id="docs-unresolved-no-layout"),
])
def test_layout_is_always_workshop_file(request_tree, tool, seat, layout, expected):
    tree = request_tree
    setup_tree(tree, layout)
    if seat != "zone":
        tree.put(tree.manifest, tree.files.read_text(tree.manifest) +
                 '\n[[assistants]]\nname = "Docs"\nagent = "docs"\n'
                 '[[assistants]]\nname = "Designer"\nrole = "designer"\nagent = "repo-designer"\n')
        tree.env["CODETEAM_SESSION"] = seat
        for key in ("CODETEAM_SWT", "CODETEAM_ZONE", "CODETEAM_OWNS"):
            tree.env.pop(key, None)
    tool_input = {"command": 'rm "$UNKNOWN"'} if tool == "Bash" else {"file_path": str(tree.root / "layout.toml")}
    result = tree.event("pretool", {"tool_name": tool, "tool_input": tool_input, "cwd": str(tree.root)})
    assert result.returncode == expected
    if expected == 0:
        assert (result.stdout, result.stderr) == ("", "")
        return
    assert ("$UNKNOWN" if tool == "Bash" else "layout.toml") in result.stderr
    assert "designer" in result.stderr.lower()
