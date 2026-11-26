"""The setup the land-v55-sets-* tests share: helpers, tests/integration/test_land_v55_real.py loaded once (its
TeamSandbox, config_state, JJ and cl); its repository_seed, sandbox and pytestmark; and the fixtures
set_with_lib_change (stage12, join-g1: set S over a joined lib change), shared_partner_commit (join-g1: lib and other
on one commit), g4_sandbox (g4, join-g1: a ZIT probe in the manifest and both members of S joined), origin_sandbox (g5-origin:
a TeamSandbox in tmp_path) and joined_set (g5-origin: an end-set probe in the manifest and both members of S joined).
land-v55-sets-squashed.py holds skip's and landing's prepared.

A test file gets it with `sets_setup = importlib.import_module("land-v55-sets-setup")`, as it gets land-v55-setup,
and binds each fixture it uses, and those the fixture names, as a module attribute under the name its tests ask for
(`sandbox = sets_setup.g4_sandbox`): pytest finds fixtures only in the test module and conftest. The runners also run
this file as a script, so importing it only defines names.

Each prepared fixture (all but origin_sandbox) is built once per module and restored at the same absolute path for
each later test (land-v55-module-prepared.py), checking R-27 around the build and each test (_config_kept): a copy at
another path would break, since jj workspaces and git worktrees record absolute paths.

The file is past the 150-line limit because it is the land-v55-sets-* tests' one setup file (small-files rule 4).
"""
import contextlib
import functools
import importlib
import json
from pathlib import Path
import shlex
import sys

import pytest

setup = importlib.import_module("land-v55-setup")
_prepared = importlib.import_module("land-v55-module-prepared")
_real = Path(__file__).resolve().parents[3] / "tests/integration"
sys.path.insert(0, str(_real))
helpers = setup.load_entry("land_v55_sets_real", _real / "test_land_v55_real.py", run=None)
repository_seed = helpers.repository_seed
sandbox = helpers.sandbox
pytestmark = helpers.pytestmark


@contextlib.contextmanager
def _config_kept(root, message=None):
    """Run the caller's step, then assert ~/.config/jj is as it was for root (R-27), with message if one is given."""
    user_config = Path.home() / ".config/jj"
    before = helpers.config_state(user_config, sandbox_paths=(root,))
    try:
        yield
    finally:
        after = helpers.config_state(user_config, sandbox_paths=(root,))
        if message:
            assert after == before, message
        else:
            assert after == before


_R27 = functools.partial(_config_kept, message="real command changed ~/.config/jj (R-27)")


@pytest.fixture
def set_with_lib_change(request, tmp_path_factory, repository_seed):
    yield from _prepared.module_prepared(request, tmp_path_factory,
                                         lambda root: _set_with_lib_change(helpers.TeamSandbox(root, repository_seed)),
                                         _R27)


def _set_with_lib_change(box):
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    app = box.commit_id("zone/app")
    lib = box.commit_id("zone/lib")
    assert app != lib
    box.land("set", "S", "lib:wl", "app:wa")
    return box, app, lib


@pytest.fixture
def shared_partner_commit(request, tmp_path_factory, repository_seed):
    yield from _prepared.module_prepared(
        request, tmp_path_factory, lambda root: _shared_partner_commit(helpers.TeamSandbox(root, repository_seed)), _R27)


def _shared_partner_commit(box):
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "other"\npath = "other"\n[land]\n',
    ))
    box.cut("bootstrap")
    box.land("folder-remove", "bootstrap")
    box.land("wo-cut", "lib", "lib-change")
    lib_tree = box.team / "wo/lib/lib-change"
    (lib_tree / "lib/l.txt").write_text("updated library\n")
    box.jj("commit", "-m", "library change", cwd=lib_tree)
    box.land("join", "lib-change")
    app, lib = box.commit_id("zone/app"), box.commit_id("zone/lib")
    box.jj("bookmark", "set", "zone/other", "-r", lib)
    assert box.commit_id("zone/other") == lib
    assert app != lib
    return box, app, lib


@pytest.fixture
def g4_sandbox(request, tmp_path_factory, repository_seed):
    yield from _prepared.module_prepared(request, tmp_path_factory,
                                         lambda root: _g4_sandbox(helpers.TeamSandbox(root, repository_seed)),
                                         _config_kept)


def _g4_sandbox(box):
    probe = box.root / "zit-probe.py"
    receipt = box.root / "zit-receipt.json"
    fail = box.root / "fail-zit"
    probe.write_text('''import json, pathlib, subprocess, sys
receipt, fail = map(pathlib.Path, sys.argv[1:3])
cwd = pathlib.Path.cwd()
def content(path):
    return path.read_text() if path.is_file() else None
parents = subprocess.run([sys.argv[3], "log", "--no-graph", "-r", "parents(@)",
                          "-T", 'commit_id ++ "\\\\n"'], check=True, capture_output=True, text=True)
receipt.write_text(json.dumps({"cwd": str(cwd), "app": content(cwd / "app/a.txt"),
                               "lib": content(cwd / "lib/l.txt"), "parents": parents.stdout.splitlines()}))
sys.exit(7 if fail.exists() else 0)
''')
    command = shlex.join(["python3", str(probe), str(receipt), str(fail), helpers.JJ])
    with box.manifest.open("a") as manifest:
        manifest.write(f"test = {json.dumps(command)}\n")
    box.land("set", "S", "lib:wl", "app:wa")
    box.land("wo-cut", "app", "wa")
    app = box.team / "wo/app/wa"
    (app / "app/a.txt").write_text("app change\n")
    box.jj("commit", "-m", "app change", cwd=app)
    box.land("join", "wa", expected=3)
    box.land("join", "wa")
    box.land("wo-cut", "lib", "wl")
    lib = box.team / "wo/lib/wl"
    (lib / "lib/l.txt").write_text("lib change\n")
    box.jj("commit", "-m", "lib change", cwd=lib)
    box.land("join", "wl", expected=3)
    box.land("join", "wl")
    return box


@pytest.fixture
def origin_sandbox(tmp_path, repository_seed):
    user_config = Path.home() / ".config/jj"
    before = helpers.config_state(user_config, sandbox_paths=(tmp_path,))
    try:
        yield helpers.TeamSandbox(tmp_path, repository_seed)
    finally:
        assert helpers.config_state(user_config, sandbox_paths=(tmp_path,)) == before


@pytest.fixture
def joined_set(request, tmp_path_factory, repository_seed):
    yield from _prepared.module_prepared(request, tmp_path_factory,
                                         lambda root: _joined_set(helpers.TeamSandbox(root, repository_seed)),
                                         _config_kept)


def _joined_set(box):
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
        box.land("join", wo, expected=3)
        box.land("join", wo)
    return box
