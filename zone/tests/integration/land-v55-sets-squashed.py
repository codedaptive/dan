"""The prepared fixtures of land-v55-sets-skip.py (skip_prepared) and land-v55-sets-landing.py (landing_prepared):
a TeamSandbox with a web lane on other/, a squash each in lib, app and web, and set S over lib and app; skip_prepared
approves all three squashes as well. Both yield (box, changes), changes mapping each zone to its squash's
(change id, commit).

A test file binds its fixture as `prepared = importlib.import_module("land-v55-sets-squashed").skip_prepared` (or
`.landing_prepared`), with `repository_seed = sets_setup.repository_seed` beside it (land-v55-sets-setup.py): pytest
finds fixtures only in the test module and conftest. The runners also run this file as a script, so importing it only
defines names.
"""
import importlib
from pathlib import Path

import pytest

helpers = importlib.import_module("land-v55-sets-setup").helpers


def _squashed_set(tmp_path, repository_seed):
    box = helpers.TeamSandbox(tmp_path, repository_seed)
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
        box.land("folder-remove", wo)
        _, change, commit = box.land("squash", zone, "-m", f"squash {zone}").stdout.split()
        changes[zone] = (change, commit)
    box.land("set", "S", "lib:wl", "app:wa")
    return box, changes


@pytest.fixture
def skip_prepared(tmp_path, repository_seed):
    user_config = Path.home() / ".config/jj"
    before = helpers.config_state(user_config, sandbox_paths=(tmp_path,))
    box, changes = _squashed_set(tmp_path, repository_seed)
    for zone in ("lib", "app", "web"):
        box.land("approve", *changes[zone])
    try:
        yield box, changes
    finally:
        assert helpers.config_state(user_config, sandbox_paths=(tmp_path,)) == before


@pytest.fixture
def landing_prepared(tmp_path, repository_seed):
    user_config = Path.home() / ".config/jj"
    before = helpers.config_state(user_config, sandbox_paths=(tmp_path,))
    box, changes = _squashed_set(tmp_path, repository_seed)
    try:
        yield box, changes
    finally:
        assert helpers.config_state(user_config, sandbox_paths=(tmp_path,)) == before
