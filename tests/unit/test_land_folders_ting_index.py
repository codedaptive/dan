# codechi:test zut
"""Folder indexing registers overlays or initializes indexes and unregisters them on deletion."""
from pathlib import Path

import pytest

from dan.landing.folders import ting_index
from dan.testing.landing_folders import folder_case
from dan.model.process import Result

REGISTER = ["ccting", "project", "register", "{f}", "--base", "/team/repo", "--kind", "overlay"]
INIT = ["ccting", "init", "-y", "{f}"]
FORGET = [["ccting", "project", "remove", "{f}"]]


@pytest.mark.parametrize("name,call,common,base_index,ccting,ran,spawned,register_exit,nested", [
    ("index registers an overlay", ting_index.index_folder, "/team/repo/.git", True, "ccting",
     [REGISTER], [], 0, False),
    ("register failure is reported without init", ting_index.index_folder, "/team/repo/.git", True, "ccting",
     [REGISTER], [], 3, False),
    ("index later registers and records exit", ting_index.index_folder_later, "/team/repo/.git", True, "ccting",
     [], [["/bin/sh", "-c", '"$0" "$@"; echo "ccting exited $?"', "ccting", "project", "register", "{f}",
           "--base", "/team/repo", "--kind", "overlay"]], 0, False),
    ("no base index keeps init", ting_index.index_folder, "/team/repo/.git", False, "ccting", [INIT], [], 0, False),
    ("no base index keeps a detached init", ting_index.index_folder_later, "/team/repo/.git", False, "ccting",
     [], [["/bin/sh", "-c", '"$0" "$@"; echo "ccting exited $?"', "ccting", "init", "-y", "{f}"]], 0, False),
    ("no clone keeps init", ting_index.index_folder, None, True, "ccting", [INIT], [], 0, False),
    ("a bare repo is no clone", ting_index.index_folder, "/team/repo.git", True, "ccting", [INIT], [], 0, False),
    ("no ccting runs nothing", ting_index.index_folder, "/team/repo/.git", True, None, [], [], 0, False),
    ("forget only unregisters, never uninit", ting_index.forget_folder, "/team/repo/.git", True, "ccting",
     FORGET, [], 0, False),
    ("forget under an indexed ancestor only unregisters the folder", ting_index.forget_folder,
     "/team/repo/.git", True, "ccting", FORGET, [], 0, True),
])
def test_ting_is_told(tmp_path, capsys, name, call, common, base_index, ccting, ran, spawned, register_exit,
                      nested):
    ports = folder_case()
    folder = tmp_path / "wt" if nested else tmp_path
    ports.files.ensure_folder(folder)
    if nested:
        ports.files.ensure_folder(tmp_path / ".ccting")
        ports.files.write_text(tmp_path / ".ccting" / "ccting.db", "")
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
    call(ports, folder)
    expand = lambda rows: [[str(folder) if a == "{f}" else a for a in row] for row in rows]
    assert seen == expand(ran)
    assert started == [(argv, {"cwd": str(folder), "log": "/team/repo/.git/worktrees/f/ccting-index.log"})
                       for argv in expand(spawned)]
    assert git == ([["git", "-C", str(folder), "rev-parse", "--path-format=absolute", "--git-common-dir", "--git-dir"]]
                   if ccting and call is not ting_index.forget_folder else [])
    if register_exit:
        stderr = capsys.readouterr().err
        assert "exited 3" in stderr
        assert "no layer" in stderr
