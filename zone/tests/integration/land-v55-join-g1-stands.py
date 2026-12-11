"""A join that rebases keeps the G1 receipts ccjin still reads as proven, and runs again only the checks it does not."""
import importlib
import json
import os
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch

import pytest


setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_join_g1_stands", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("after,exit_code,joins,printed", [
    ({"tests-unit": "proven"}, None, 2, ["receipt stands: tests-unit"]),
    ({"tests-unit": "proven", "tests-runtime": "unproven"}, 3, 1, ["receipt stands: tests-unit", "runs again: tests-runtime"]),
], ids=["stands", "one-runs-again"])
def test_join_g1_stands(tmp_path, monkeypatch, capsys, after, exit_code, joins, printed):
    root = tmp_path / "team"
    tree = root / "wo/app/w"
    tree.mkdir(parents=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{tmp_path / "repo"}"\nworktree_root = "{root}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\nroot_files = ["jin.toml"]\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    team.wo_file("w").write_text(json.dumps({"wo": "w", "zone": "app", "tree": str(tree),
                                             "workspace": "w", "bookmark": "zone/app", "paths": ["app"]}))
    join = patch.object(cl.codeteam_jj, "join", side_effect=[
        SimpleNamespace(status="moved", conflicts={}, warning=None),
        SimpleNamespace(status="joined", conflicts={}, warning=None)]).start()
    for name, value in (("carry_receipts", None), ("uncommitted", ""), ("pass_stands", False),
                        ("require_tool_check", {"tree": "t", "own_diff": "a" * 64, "exit": 0}),
                        ("carry_tool_check", True), ("zone_set", None), ("request_partners", []),
                        ("zone_boundary", "boundary"), ("git", SimpleNamespace(stdout="boundary\n")),
                        ("remove_request_tree", None)):
        patch.object(cl, name, return_value=value).start()
    patch.object(cl, "ccjin_unit_status", create=True, return_value=after).start()
    patch.object(cl.codeteam_jj, "zit_lock", return_value=nullcontext()).start()
    try:
        with pytest.raises(SystemExit) if exit_code else nullcontext() as exited:
            cl.cmd_join(team, SimpleNamespace(wo="w"))
    finally:
        patch.stopall()
    lines = capsys.readouterr().out.splitlines()

    assert (exited.value.code if exit_code else None) == exit_code
    assert join.call_count == joins
    assert all(line in lines for line in printed)
