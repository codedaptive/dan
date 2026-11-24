"""G7 check steps use the folders reached by the landing."""
import importlib
import os
import shlex

import pytest

setup = importlib.import_module("land-v55-setup")
repo_setup = importlib.import_module("land-v55-repo-setup")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration group only")


@pytest.mark.parametrize("zones,paths,slot,expected", [
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/b"], "c": ["crates/c"]},
        ["crates/a/src/x.rs", "crates/b/src/x.rs"], "make check",
        [("compile a, b (crates/a, crates/b)",
          "ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {land} {manifest} g7-check a=crates/a b=crates/b")],
        id="several-folders"),
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/a"], "c": ["crates/c"]},
        ["crates/a/src/x.rs", "crates/c/src/x.rs"], "make check",
        [("compile a, b, c (crates/a, crates/c)",
          "ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {land} {manifest} g7-check a=crates/a b=crates/a c=crates/c")],
        id="shared-folder-combined"),
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/a"]}, ["crates/a/src/x.rs"], "make check",
        [("compile a, b (crates/a)",
          "ZONE_CHECK=1 ZONE_CHECK_CMD='make check' {land} {manifest} g7-check a=crates/a b=crates/a")],
        id="one-folder-two-zones"),
    pytest.param(
        {"a": ["crates/a"], "b": ["crates/b"]}, ["crates/a/src/x.rs", "crates/b/src/x.rs"], "",
        [("compile a (crates/a)", "ZONE_CHECK=1 ZONE_CHECK_CMD='' {land} {manifest} g7-check a=crates/a"),
         ("compile b (crates/b)", "ZONE_CHECK=1 ZONE_CHECK_CMD='' {land} {manifest} g7-check b=crates/b")],
        id="make-only"),
])
def test_g7_commands_one_check_for_reached_folders(monkeypatch, tmp_path, zones, paths, slot, expected):
    repo, manifest = repo_setup.g7_check_folders_repo(tmp_path, zones, slot)
    cl = setup.land_module(monkeypatch, tmp_path, "cl_g7_check_folders")
    team = cl.Team(manifest)
    commands = cl.g7_commands(team, repo, "HEAD", paths)
    substitutions = {"land": shlex.quote(str(cl.HERE / "codeteam-land")), "manifest": shlex.quote(str(manifest))}
    assert [step for step in commands if step["step"].startswith("compile ")] == [
        {"step": label, "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; "
                                   + command.format(**substitutions) + "\n)"}
        for label, command in expected
    ]
