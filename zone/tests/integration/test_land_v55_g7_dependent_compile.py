"""G7 compiles a dependent package even when affected tests name only its dependency, unless the change is a document."""
import importlib
import json
import os
import subprocess
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("changed_path,expected_present", [
    ("crates/base/src/lib.rs", True),
    ("crates/base/NOTES.md", False),
])
def test_g7_compiles_dependent_zone_with_test_owner_map(tmp_path, changed_path, expected_present):
    repo = tmp_path / "repo"
    for crate in ("base", "user"):
        folder = repo / "crates" / crate
        folder.mkdir(parents=True)
        dependencies = '\n[dependencies]\nbase = { path = "../base" }\n' if crate == "user" else ""
        (folder / "Cargo.toml").write_text(f'[package]\nname = "{crate}"\nversion = "0.1.0"\n{dependencies}')
    changed = repo / "crates/base/src/lib.rs"
    changed.parent.mkdir(parents=True)
    changed.write_text("pub fn base() {}\n")
    (repo / "crates/base/NOTES.md").write_text("Notes\n")
    affected = repo / "crates/base/tests/test_base.rs"
    affected.parent.mkdir(parents=True)
    affected.write_text("#[test]\nfn test_base() {}\n")
    (repo / "owners.json").write_text(json.dumps({"lanes": {"base": ["test_base"], "user": ["test_user"]}}))
    home = tmp_path / "home"
    home.mkdir()
    env = setup.isolated_env(home)
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "-c", "user.email=test@example.invalid", "-c", "user.name=Test",
                    "commit", "-qm", "initial"], check=True, env=env)
    (repo / ".codegraph").mkdir()
    codegraph = tmp_path / "codegraph"
    codegraph.write_text('#!/bin/sh\nprintf \'%s\\n\' \'{"affectedTests": ["crates/base/tests/test_base.rs"]}\'\n')
    codegraph.chmod(0o755)
    env["CODETEAM_CODEGRAPH"] = str(codegraph)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'''repo = "{repo}"
worktree_root = "{tmp_path / 'team'}"
[land]
enabled = true
v55 = true
test_owners = "owners.json"
[env]
ZONE_CHECK_CMD = "make check"
[[lanes]]
name = "base"
path = "."
owns = ["crates/base"]
[[lanes]]
name = "user"
path = "."
owns = ["crates/user"]
''')
    with patch.dict(os.environ, env, clear=True):
        cl = setup.load_entry("cl_g7_dependent_compile", run=None, env=env, clear=True, register=True)
        team = cl.Team(manifest, create=True)
        steps = cl.g7_commands(team, repo, "HEAD", [changed_path])
    assert any("crates/user" in step["step"] for step in steps if step["step"].startswith("compile ")) is expected_present
