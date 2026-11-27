"""The prepared fixtures of land-v55-sets-skip.py and land-v55-squash-hold.py (skip_prepared) and
land-v55-sets-landing.py (landing_prepared):
a TeamSandbox with a web lane on other/, a squash each in lib, app and web, and set S over lib and app; skip_prepared
approves all three squashes as well. Both yield (box, changes), changes mapping each zone to its squash's
(change id, commit).

A test file binds its fixture as `prepared = importlib.import_module("land-v55-sets-squashed").skip_prepared` (or
`.landing_prepared`), with `repository_seed = sets_setup.repository_seed` beside it (land-v55-sets-setup.py): pytest
finds fixtures only in the test module and conftest. The runners also run this file as a script, so importing it only
defines names.

Both are built once per module and restored at the same absolute path for each later test
(land-v55-module-prepared.py), checking R-27 around the build and each test (sets_setup._config_kept): a copy at another
path would break, since jj workspaces and git worktrees record absolute paths.
"""
import importlib

import pytest

_prepared = importlib.import_module("land-v55-module-prepared")
sets_setup = importlib.import_module("land-v55-sets-setup")
helpers = sets_setup.helpers


def _squashed_set(box):
    box.manifest.write_text(box.manifest.read_text().replace(
        '[land]\n', '[[lanes]]\nname = "web"\npath = "other"\n[land]\n',
    ))
    changes = {}
    for zone, wo, path, content in (
        ("lib", "wl", "lib/l.txt", "lib work\n"),
        ("app", "wa", "app/a.txt", "app work\n"),
        ("web", "ww", "other/hidden.txt", "web work\n"),
    ):
        box.land("wo-cut", zone, wo)
        tree = box.team / "wo" / zone / wo
        (tree / path).write_text(content)
        box.jj("commit", "-m", wo, cwd=tree)
        box.land("join", wo)
        _, change, commit = box.land("squash", zone, "-m", f"squash {zone}").stdout.split()
        changes[zone] = (change, commit)
    box.land("set", "S", "lib:wl", "app:wa")
    return box, changes


def _approved_set(box):
    box, changes = _squashed_set(box)
    for zone in ("lib", "app", "web"):
        box.land("approve", *changes[zone])
    return box, changes


@pytest.fixture
def skip_prepared(request, tmp_path_factory, repository_seed):
    yield from _prepared.module_prepared(request, tmp_path_factory,
                                         lambda root: _approved_set(helpers.TeamSandbox(root, repository_seed)),
                                         sets_setup._config_kept)


@pytest.fixture
def landing_prepared(request, tmp_path_factory, repository_seed):
    yield from _prepared.module_prepared(request, tmp_path_factory,
                                         lambda root: _squashed_set(helpers.TeamSandbox(root, repository_seed)),
                                         sets_setup._config_kept)
