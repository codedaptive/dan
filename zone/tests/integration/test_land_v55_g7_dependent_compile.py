"""G7 compiles a dependent package even when affected tests name only its dependency,
unless the change is a plain document (a docs_only_suffixes file outside the code_read_docs prefixes and not a
contract file), which gets no steps."""
import importlib
import os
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
    repo, env, manifest = setup.dependent_crates_team(tmp_path)
    with patch.dict(os.environ, env, clear=True):
        cl = setup.load_entry("cl_g7_dependent_compile", run=None, env=env, clear=True, register=True)
        team = cl.Team(manifest, create=True)
        steps = cl.g7_commands(team, repo, "HEAD", [changed_path])
    if expected_present:
        assert any("crates/user" in step["step"] for step in steps if step["step"].startswith("compile "))
    else:
        assert steps == []
