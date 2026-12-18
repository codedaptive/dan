# codechi:test zut
"""Dan registers the folders it makes as Ting overlays over the repo clone's base index, and unregisters those it
removes; a clone with no base index keeps a folder index of its own."""
from pathlib import Path

import pytest

from dan.landing.folders import ting_index
from dan.testing.landing_folders import folder_case
from dan.model.process import Result

CLONE = "/team/repo"
SEED = ["ccting", "project", "seed", "{f}"]
REGISTER = ["ccting", "project", "register", "{f}", "--base", CLONE, "--kind", "overlay"]
INIT = ["ccting", "init", "-y", "{f}"]
LATER = ["/bin/sh", "-c", '"$0" project seed "$1" && exec "$0" project register "$1" --base "$2" --kind overlay'
         ' || exec "$0" init -y "$1"', "ccting", "{f}", CLONE]
FORGET = [["ccting", "project", "remove", "{f}"], ["ccting", "uninit", "--force", "{f}"]]


@pytest.mark.parametrize("name,call,common,base_index,ccting,ran,spawned,seed_exit", [
    ("index seeds then registers an overlay", ting_index.index_folder, CLONE + "/.git\n", True, "ccting",
     [SEED, REGISTER], [], 0),
    ("index later does both in one detached shell", ting_index.index_folder_later, CLONE + "/.git\n", True, "ccting",
     [], [LATER], 0),
    ("no base index keeps init", ting_index.index_folder, CLONE + "/.git\n", False, "ccting", [INIT], [], 0),
    ("no base index keeps a detached init", ting_index.index_folder_later, CLONE + "/.git\n", False, "ccting",
     [], [INIT], 0),
    ("no clone keeps init", ting_index.index_folder, None, True, "ccting", [INIT], [], 0),
    ("a bare repo is no clone", ting_index.index_folder, CLONE + ".git\n", True, "ccting", [INIT], [], 0),
    ("no ccting runs nothing", ting_index.index_folder, CLONE + "/.git\n", True, None, [], [], 0),
    ("forget unregisters then drops the layer", ting_index.forget_folder, CLONE + "/.git\n", True, "ccting",
     FORGET, [], 0),
    ("a failed seed keeps init, never a layerless register", ting_index.index_folder, CLONE + "/.git\n", True,
     "ccting", [SEED, INIT], [], 3),
])
def test_ting_is_told(tmp_path, name, call, common, base_index, ccting, ran, spawned, seed_exit):
    ports = folder_case()
    ports.files.ensure_folder(tmp_path)
    if base_index:
        ports.files.ensure_folder(Path(CLONE) / ".ccting")
        ports.files.write_text(Path(CLONE) / ".ccting" / "ccting.db", "")
    ports.find_tool = lambda name: (ccting, [])
    seen, started = [], []
    ports.proc.programs["ccting"] = lambda c: (seen.append(list(c.argv)) or 0,
                                               Result(seed_exit if c.argv[1:3] == ("project", "seed") else 0, b""))
    ports.proc.programs["git"] = lambda c: (0, Result(0 if common else 128, (common or "").encode()))
    ports.proc.spawn_detached = lambda argv, **kw: started.append(list(argv)) or 1
    call(ports, tmp_path)
    expand = lambda rows: [[str(tmp_path) if a == "{f}" else a for a in row] for row in rows]
    assert seen == expand(ran)
    assert started == expand(spawned)
