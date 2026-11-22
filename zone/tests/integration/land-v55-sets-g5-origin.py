"""Landing-set G5 and G4 origin changes through real jj workspaces."""
import importlib
import json
from pathlib import Path
import shlex
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/integration"))
_helpers = setup.load_entry("sets_g5_origin_sandbox", ROOT / "tests/integration/test_land_v55_real.py", run=None)
repository_seed = _helpers.repository_seed
pytestmark = _helpers.pytestmark


@pytest.fixture
def sandbox(tmp_path, repository_seed):
    user_config = Path.home() / ".config/jj"
    before = _helpers.config_state(user_config, sandbox_paths=(tmp_path,))
    try:
        yield _helpers.TeamSandbox(tmp_path, repository_seed)
    finally:
        assert _helpers.config_state(user_config, sandbox_paths=(tmp_path,)) == before


@pytest.mark.parametrize("conflict,exit_code", [(False, 0), (True, 2)], ids=["clean", "partner-conflict"])
def test_would_merge_includes_partner_squash(sandbox, conflict, exit_code):
    box = sandbox
    changes = {}
    for zone, wo, path, content in (
        ("lib", "wl", "lib/l.txt", "lib work\n"),
        ("app", "wa", "app/a.txt", "app work\n"),
    ):
        box.land("wo-cut", zone, wo)
        tree = box.team / "wo" / zone / wo
        (tree / path).write_text(content)
        box.jj("commit", "-m", wo, cwd=tree)
        box.land("join", wo)
        box.land("folder-remove", wo)
        _, change, _ = box.land("squash", zone, "-m", f"squash {zone}").stdout.split()
        changes[zone] = change
    box.land("set", "S", "lib:wl", "app:wa")
    if conflict:
        box.jj("new", box.seed)
        (box.repo / "lib/l.txt").write_text("integration competing edit\n")
        box.jj("commit", "-m", "integration side")
        box.jj("bookmark", "set", "integration", "-r", "@-")
        box.land("accept-positions")
    before = box.git("rev-parse", "integration").stdout.strip()
    result = box.land("would-merge", changes["app"], expected=exit_code)
    output = result.stdout + result.stderr
    assert f'would-merge {changes["app"]}: {"conflicted" if conflict else "clean"}' in output
    if conflict:
        assert "lib/l.txt" in output
    assert box.git("rev-parse", "integration").stdout.strip() == before


@pytest.fixture
def joined_set(sandbox):
    box = sandbox
    probe = box.root / "zit-probe.py"
    probe.write_text('''import json, pathlib, sys
sets, marker = map(pathlib.Path, sys.argv[1:])
if marker.exists():
    data = json.loads(sets.read_text())
    del data["S"]
    sets.write_text(json.dumps(data))
''')
    command = shlex.join(["python3", str(probe), str(box.land_dir / "v55-sets.json"), str(box.root / "end-set")])
    with box.manifest.open("a") as manifest:
        manifest.write(f"test = {json.dumps(command)}\n")
    box.land("set", "S", "lib:wl", "app:wa")
    for zone, wo, path, content in (
        ("app", "wa", "app/a.txt", "app change\n"),
        ("lib", "wl", "lib/l.txt", "lib change\n"),
    ):
        box.land("wo-cut", zone, wo)
        tree = box.team / "wo" / zone / wo
        (tree / path).write_text(content)
        box.jj("commit", "-m", wo, cwd=tree)
        box.land("join", wo)
        box.land("folder-remove", wo)
    return box


def test_zit_pass_when_set_ends_during_probe(joined_set):
    box = joined_set
    (box.root / "end-set").write_text("end\n")
    result = box.land("zit", "lib")
    output = result.stdout + result.stderr
    assert "zit lib: set S is gone; the pass is not recorded" in output
    assert "zit lib: PASS" in output
    assert "Traceback" not in output
    assert "S" not in json.loads((box.land_dir / "v55-sets.json").read_text())


def test_squash_requires_g4_again_after_own_origin_moves(joined_set):
    box = joined_set
    box.land("zit", "lib")
    old_lib = box.commit_id("zone/lib")
    app = box.commit_id("zone/app")
    box.jj("new", box.seed)
    (box.repo / "other/hidden.txt").write_text("new main origin\n")
    box.jj("commit", "-m", "new main origin")
    box.jj("bookmark", "set", "main", "-r", "@-")
    box.jj("rebase", "-s", "zone/lib", "-d", "main")
    moved_lib = box.commit_id("zone/lib")
    assert moved_lib != old_lib
    assert box.commit_id("zone/app") == app
    assert box.jj("log", "--no-graph", "-r", f"{old_lib} & ancestors(zone/lib)",
                  "-T", "commit_id").stdout == ""
    bookmarks = box.jj("bookmark", "list").stdout
    held = box.land("squash", "lib", "-m", "lib squash", expected=3)
    assert "run zit again" in held.stderr
    assert box.commit_id("zone/lib") == moved_lib
    assert box.commit_id("zone/app") == app
    assert box.jj("bookmark", "list").stdout == bookmarks
    box.land("zit", "lib")
    result = box.land("squash", "lib", "-m", "lib squash")
    assert result.stdout.startswith("squash ")
    assert box.commit_id("zone/app") == app


def test_squash_can_relabel_after_own_squash_without_origin_or_partner_move(joined_set):
    box = joined_set
    assert "zit lib: PASS" in box.land("zit", "lib").stdout
    box.land("squash", "lib", "-m", "first squash")
    main = box.commit_id("main")
    app = box.commit_id("zone/app")

    box.land("squash", "lib", "-m", "relabel")
    assert box.jj("log", "--no-graph", "-r", "zone/lib", "-T", "description").stdout.strip() == "relabel"
    assert box.commit_id("main") == main
    assert box.commit_id("zone/app") == app


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-q", __file__]))
