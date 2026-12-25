# codechi:test zut
"""Folder indexing registers overlays or initializes indexes and removes them on deletion."""
import json
from pathlib import Path

import pytest

from dan.landing.folders import ting_index
from dan.testing.landing_folders import folder_case
from dan.model.process import Result

REGISTER = ["ccting", "project", "register", "{f}", "--base", "/team/repo", "--kind", "overlay"]
INIT = ["ccting", "init", "-y", "{f}"]


@pytest.mark.parametrize("name,call,common,base_index,ccting,ran,spawned,register_exit", [
    ("index registers an overlay", ting_index.index_folder, "/team/repo/.git", True, "ccting",
     [REGISTER], [], 0),
    ("register failure is reported without init", ting_index.index_folder, "/team/repo/.git", True, "ccting",
     [REGISTER], [], 3),
    ("index later registers and records exit", ting_index.index_folder_later, "/team/repo/.git", True, "ccting",
     [], [["/bin/sh", "-c", '"$0" "$@"; echo "ccting exited $?"', "ccting", "project", "register", "{f}",
           "--base", "/team/repo", "--kind", "overlay"]], 0),
    ("no base index keeps init", ting_index.index_folder, "/team/repo/.git", False, "ccting", [INIT], [], 0),
    ("no base index keeps a detached init", ting_index.index_folder_later, "/team/repo/.git", False, "ccting",
     [], [["/bin/sh", "-c", '"$0" "$@"; echo "ccting exited $?"', "ccting", "init", "-y", "{f}"]], 0),
    ("no clone keeps init", ting_index.index_folder, None, True, "ccting", [INIT], [], 0),
    ("a bare repo is no clone", ting_index.index_folder, "/team/repo.git", True, "ccting", [INIT], [], 0),
    ("no ccting runs nothing", ting_index.index_folder, "/team/repo/.git", True, None, [], [], 0),
])
def test_ting_is_told(tmp_path, capsys, name, call, common, base_index, ccting, ran, spawned, register_exit):
    ports = folder_case()
    ports.files.ensure_folder(tmp_path)
    if base_index:
        ports.files.ensure_folder(Path("/team/repo/.ccting"))
        ports.files.write_text(Path("/team/repo/.ccting/ccting.db"), "")
    ports.find_tool = lambda name: (ccting, [])
    seen, started, git = [], [], []
    ports.proc.programs["ccting"] = lambda c: (seen.append(list(c.argv)) or 0,
        Result(register_exit if c.argv[1:3] == ("project", "register") else 0,
               b"", b"no layer" if register_exit else b""))
    ports.proc.programs["git"] = lambda c: (git.append(list(c.argv)) or 0,
        Result(0 if common else 128, f"{common}\n/team/repo/.git/worktrees/f\n".encode() if common else b""))
    ports.proc.spawn_detached = lambda argv, **kw: started.append((list(argv), kw)) or 1
    call(ports, tmp_path)
    expand = lambda rows: [[str(tmp_path) if a == "{f}" else a for a in row] for row in rows]
    assert seen == expand(ran)
    assert started == [(argv, {"cwd": str(tmp_path), "log": "/team/repo/.git/worktrees/f/ccting-index.log"})
                       for argv in expand(spawned)]
    assert git == ([["git", "-C", str(tmp_path), "rev-parse", "--path-format=absolute", "--git-common-dir", "--git-dir"]]
                   if ccting else [])
    if register_exit:
        stderr = capsys.readouterr().err
        assert "exited 3" in stderr
        assert "no layer" in stderr


@pytest.mark.parametrize("root,own_index,linked,expected,stderr", [
    ("/team/work/request", True, False,
     [("ccting", "project", "list", "--json"), ("ccting", "project", "remove", "/team/work/request")], ""),
    ("/team/work/sibling", True, False, [("ccting", "project", "list", "--json")], ""),
    ("/team/work", True, False, [("ccting", "project", "list", "--json")],
     "ccting /team/work/request: left /team/work registered\n"),
    ("/team/work/target", True, True, [("ccting", "project", "list", "--json")],
     "ccting /team/work/request: left /team/work/target registered\n"),
    ("/team/work/request", False, False, [("ccting", "project", "list", "--json")],
     "ccting /team/work/request: left /team/work/request registered\n"),
], ids=["exact", "sibling", "parent", "linked", "no-own-index"])
def test_forget_folder(root, own_index, linked, expected, stderr, capsys):
    ports = folder_case()
    folder = Path("/team/work/request")
    target = Path("/team/work/target") if linked else folder
    ports.files.ensure_folder(target)
    if linked:
        ports.files.symlink(folder, target)
    if own_index:
        ports.files.ensure_folder(target / ".ccting")
        ports.files.write_text(target / ".ccting/ccting.db", "index")
    ports.find_tool = lambda name: ("ccting", [])
    calls = []
    ports.proc.programs["ccting"] = lambda inv: (calls.append((inv.argv, inv.cwd)) or 0,
        Result(0, json.dumps({"projects": [{"root": root}]}).encode()))
    ting_index.forget_folder(ports, folder)
    assert calls == [(args, "/team/work/request") for args in expected]
    assert capsys.readouterr().err == stderr
    assert ports.files.is_dir(target)
    if own_index:
        assert ports.files.read_text(target / ".ccting/ccting.db") == "index"
