# codechi:test zut
"""Folder indexing registers overlays or initializes indexes and unregisters them on deletion."""
import json
from pathlib import Path

import pytest

from dan.landing.folders import ting_index
from dan.testing.landing_folders import folder_case
from dan.model.files import FileInfo
from dan.model.process import Result

REGISTER = ["ccting", "project", "register", "{f}", "--base", "/team/repo", "--kind", "overlay"]
INIT = ["ccting", "init", "-y", "{f}"]
LIST = ["ccting", "project", "list", "--json"]
FORGET = [LIST, ["ccting", "project", "remove", "{f}"]]


@pytest.mark.parametrize("name,call,common,base_index,ccting,ran,spawned,register_exit,case", [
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
] + [pytest.param(name, ting_index.forget_folder, None, False, "ccting", ran, [], 0, case, id=name)
     for name, case, ran in [
         ("own-exact", {"index": "own", "root": "folder"}, FORGET),
         ("own-symlink-root", {"index": "own", "root": "alias"}, FORGET),
         ("own-parent-registered", {"index": "own", "root": "parent", "log": True}, [LIST]),
         ("linked-index-dir", {"index": "linked-dir", "root": "folder"}, [LIST]),
         ("linked-index-db", {"index": "linked-db", "root": "folder"}, [LIST]),
         ("indexed-ancestor", {"index": "ancestor", "root": "parent", "log": True}, [LIST]),
         ("stale-exact", {"index": "none", "root": "folder", "log": True}, [LIST]),
         ("fifo-index-db", {"index": "fifo", "root": "folder", "log": True}, [LIST]),
         ("plain-unregistered", {"index": "none", "root": "none", "quiet": True}, [LIST]),
     ]] + [pytest.param("forget-no-ccting", ting_index.forget_folder, None, False, None, [], [], 0,
                        {"index": "own", "root": "folder"}, id="forget-no-ccting")])
def test_ting_is_told(tmp_path, capsys, name, call, common, base_index, ccting, ran, spawned, register_exit,
                      case):
    ports = folder_case()
    folder = tmp_path / "wt" if case else tmp_path
    ports.files.ensure_folder(folder)
    roots = []
    if case:
        paths = {"folder": folder, "parent": tmp_path, "alias": tmp_path / "alias"}
        if case["root"] == "alias":
            ports.files.symlink(paths["alias"], folder)
        roots = [paths[case["root"]]] if case["root"] in paths else []
        index = case["index"]
        if index == "ancestor":
            ports.files.ensure_folder(tmp_path / ".ccting")
            ports.files.write_text(tmp_path / ".ccting" / "ccting.db", "ancestor index")
        if index in ("linked-dir", "linked-db"):
            ports.files.ensure_folder(tmp_path / "outside")
            ports.files.write_text(tmp_path / "outside" / "ccting.db", "outside index")
        if index == "linked-dir":
            ports.files.symlink(folder / ".ccting", tmp_path / "outside")
        elif index in ("own", "linked-db"):
            ports.files.ensure_folder(folder / ".ccting")
            if index == "own":
                ports.files.write_text(folder / ".ccting" / "ccting.db", "own index")
            else:
                ports.files.symlink(folder / ".ccting" / "ccting.db", tmp_path / "outside" / "ccting.db")
        if index == "fifo":
            fifo, exists, info = folder / ".ccting" / "ccting.db", ports.files.exists, ports.files.info
            ports.files.ensure_folder(fifo.parent)
            ports.files.exists = lambda p: Path(p) == fifo or exists(p)
            ports.files.info = lambda p, **kw: (FileInfo(0, 0, 9, 0o644, False, False) if Path(p) == fifo
                                                else info(p, **kw))
    if base_index:
        ports.files.ensure_folder(Path("/team/repo/.ccting"))
        ports.files.write_text(Path("/team/repo/.ccting/ccting.db"), "")
    ports.find_tool = lambda name: (ccting, [])
    seen, started, git = [], [], []
    ports.proc.programs["ccting"] = lambda c: (seen.append(list(c.argv)) or 0,
        Result(register_exit if c.argv[1:3] == ("project", "register") else 0,
               json.dumps({"projects": [{"root": str(root)} for root in roots]}).encode()
               if c.argv[1:] == ("project", "list", "--json") else b"",
               b"no layer" if register_exit else b""))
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
    stderr = capsys.readouterr().err
    if register_exit:
        assert "exited 3" in stderr
        assert "no layer" in stderr
    if case and case.get("log"):
        assert f"ccting {folder}: left {roots[0]} registered" in stderr.splitlines()
    if case and case.get("quiet"):
        assert stderr == ""
    if case and case["index"] == "ancestor":
        assert ports.files.read_text(tmp_path / ".ccting" / "ccting.db") == "ancestor index"


@pytest.mark.parametrize("projects,removes,lines", [
    pytest.param([{"root": "/team/work/gone", "commonDir": "/team/repo/.git"},
                  {"root": "/team/repo", "commonDir": "/team/repo/.git"}],
                 [["ccting", "project", "remove", "/team/work/gone"]], [],
                 id="gone-worktree-of-live-repo-removed"),
    pytest.param([{"root": "/team/work/gone", "commonDir": "/team/repo/.git"},
                  {"root": "/team/repo", "commonDir": "/team/repo/.git"},
                  {"root": "/team/other-wt", "commonDir": "/team/repo/.git"},
                  {"root": "/team/another-wt", "commonDir": "/team/repo/.git"}],
                 [["ccting", "project", "remove", "/team/work/gone"]], [],
                 id="gone-worktree-with-two-live-worktrees-removed"),
    pytest.param([{"root": "/team/work/gone"}, {"root": "/team/work"}], [],
                 ["ccting /team/work/gone: left /team/work/gone registered",
                  "ccting /team/work/gone: left /team/work registered"], id="ancestor-kept-and-named"),
    pytest.param([{"root": "/team/work/gone"}, {"root": "/team/work/gone/sub"}], [],
                 ["ccting /team/work/gone: left /team/work/gone registered",
                  "ccting /team/work/gone: left /team/work/gone/sub registered"], id="nested-kept-and-named"),
    pytest.param([{"root": "/team/work/gone", "commonDir": "/team/work/gone/.git"},
                  {"root": "/team/other-wt", "commonDir": "/team/work/gone/.git"}], [],
                 ["ccting /team/work/gone: left /team/work/gone registered"],
                 id="gone-base-with-live-worktree-kept"),
    pytest.param([{"root": "/team/work/gone"}],
                 [["ccting", "project", "remove", "/team/work/gone"]], [], id="no-common-dir-removed"),
    pytest.param([{"root": "/team/work/gone-2"}], [], [], id="unrelated-ignored"),
])
def test_forget_gone_folder(capsys, projects, removes, lines):
    ports = folder_case()
    clone, folder = Path("/team/clone"), Path("/team/work/gone")
    ports.files.ensure_folder(clone)
    ports.files.ensure_folder(folder.parent)
    assert not ports.files.exists(folder)
    ports.find_tool = lambda name: (name, [])
    seen = []

    def ccting(call):
        assert "uninit" not in call.argv
        seen.append((list(call.argv), call.cwd))
        return 0, Result(0, json.dumps({"projects": projects}).encode())

    ports.proc.programs["ccting"] = ccting
    ports.proc.programs["tingclean"] = lambda call: pytest.fail(f"unexpected tingclean: {call.argv}")
    ting_index.forget_gone_folder(ports, clone, folder)
    assert seen == [(argv, "/team/clone") for argv in [LIST, *removes]]
    assert capsys.readouterr().err.splitlines() == lines
