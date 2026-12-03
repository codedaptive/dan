"""G7 sends missing-item failures to the squashes that removed the name."""
import importlib
import os
from unittest.mock import Mock

import pytest


setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("failure, removed_a, removed_b, added_a, expected, finding", [
    pytest.param("crates/cli/src/check/settle_rule.rs:46 error[E0425]: cannot find function `run_clippy_with_config_files_as` in crate `engines`",
                 "run_clippy_with_config_files_as", "other", "", ["A"], False, id="htao-owner-has-squash"),
    pytest.param("crates/cli/src/check/settle_rule.rs:46 ImportError: cannot import name 'Engine' from 'engines'",
                 "Engine", "other", "", ["A"], False, id="python-import"),
    pytest.param("crates/cli/src/check/settle_rule.rs:46 AttributeError: module 'engines' has no attribute 'drive'",
                 "drive", "other", "", ["A"], False, id="python-attribute"),
    pytest.param("crates/cli/src/check/settle_rule.rs:46 error[E0425]: cannot find function `run` in crate `engines`",
                 "run", "run", "", ["A", "B"], False, id="two-removers"),
    pytest.param("crates/cli/src/check/settle_rule.rs:46 error[E0425]: cannot find function `run` in crate `engines`",
                 "run", "other", "fn run() {}\n", ["A"], False, id="removed-and-added-elsewhere"),
    pytest.param("other/test.py:4 ImportError: cannot import name 'X' from 'engines'",
                 "X_extra", "other", "", [], True, id="no-whole-word-match-fix-forward"),
    pytest.param("error[E0425]: cannot find function `run` in crate `engines`",
                 "run", "other", "", ["A"], False, id="placeless-remover"),
])
def test_failing_members_removed_name(tmp_path, monkeypatch, failure, removed_a, removed_b, added_a, expected, finding):
    cl = setup.land_module(monkeypatch, tmp_path, "removed_name_codeteam_land")
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    for directory in ("engines", "other_engine", "crates/cli/src/check"):
        (repo / directory).mkdir(parents=True)
    (repo / "engines/a.rs").write_text(f"fn {removed_a}() {{}}\n")
    (repo / "other_engine/b.rs").write_text(f"fn {removed_b}() {{}}\n")
    (repo / "crates/cli/src/check/settle_rule.rs").write_text("old cli\n")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "base")
    (repo / "engines/a.rs").write_text("// removed\n")
    if added_a:
        (repo / "engines/moved.rs").write_text(added_a)
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "engines squash")
    commit_a = setup.git_out(repo, "rev-parse", "HEAD")
    (repo / "other_engine/b.rs").write_text("// removed\n")
    setup.git_out(repo, "commit", "-qam", "other engines squash")
    commit_b = setup.git_out(repo, "rev-parse", "HEAD")
    (repo / "crates/cli/src/check/settle_rule.rs").write_text("new cli\n")
    setup.git_out(repo, "commit", "-qam", "cli squash")
    commit_c = setup.git_out(repo, "rev-parse", "HEAD")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\norchestrator = "Orc-Codeteam-jj"\n')
    team = cl.Team(manifest)
    team.zones = {"engines": ["engines"], "other_engine": ["other_engine"],
                  "cli": ["crates/cli"], "other": ["other"]}
    team.notify = Mock()
    rec = {"batch": [
        {"change_id": "A", "zone": "engines", "commit": commit_a, "changed": ["engines/a.rs"]},
        {"change_id": "B", "zone": "other_engine", "commit": commit_b, "changed": ["other_engine/b.rs"]},
        {"change_id": "C", "zone": "cli", "commit": commit_c, "changed": ["crates/cli/src/check/settle_rule.rs"]},
    ]}
    failures = cl.placed_failures(team, rec, [failure])
    assert failures == [failure]
    assert cl.failing_members(team, repo, rec, failures) == (
        {change_id: [failure] for change_id in expected}, [failure] if finding else [])
    findings = list(cl.all_findings(team))
    if finding:
        assert [(item["zone"], item["where"], item["what"]) for item in findings] == [
            ("other", "other/test.py:4", failure)]
        assert team.notify.call_count == 1
    else:
        assert findings == []
        team.notify.assert_not_called()
