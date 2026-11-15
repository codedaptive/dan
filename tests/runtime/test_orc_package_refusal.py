"""R-41: route package changes away from the orc to their owning lane."""
import json
import sys
import tomllib
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share" / "claude-hooks"))
from orc_package_refusal import orc_package_refusal


@pytest.fixture
def setup_team(tmp_path):
    team = tmp_path / "team-product"
    repo = tmp_path / "repo"
    (team / "team").mkdir(parents=True)
    (repo / ".git").mkdir(parents=True)
    manifest = tmp_path / "product.toml"
    home = tmp_path / "codeteam"

    def configure(lanes, owns=()):
        (team / "team/team.json").write_text(json.dumps({"lanes": lanes}))
        manifest.write_text(
            f"product = {json.dumps('product')}\n"
            f"worktree_root = {json.dumps(str(team))}\n"
            f"repo = {json.dumps(str(repo))}\n"
            f"orchestrator_owns = {json.dumps(list(owns))}\n"
        )

    def package(root, name):
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "Cargo.toml").touch()
        return folder

    configure({"cli": {"path": "crates/cli"}, "gitio": {"path": "crates/gitio"}})
    return team, repo, manifest, home, configure, package


def test_lane_path_owns_package(setup_team):
    _, repo, manifest, home, _, package = setup_team
    pkg = package(repo, "crates/cli")
    reason = orc_package_refusal(pkg / "src/main.rs", manifest, home)
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_lane_owns_claim_routes_package(setup_team):
    _, repo, manifest, home, configure, package = setup_team
    configure({"tools": {"path": "tools", "owns": ["crates/tool"]}})
    pkg = package(repo, "crates/tool")
    reason = orc_package_refusal(pkg / "src/main.rs", manifest, home)
    assert "`crates/tool`" in reason
    assert "tools" in reason


def test_unclaimed_package_reports_no_lane(setup_team):
    _, repo, manifest, home, _, package = setup_team
    pkg = package(repo, "crates/stray")
    assert "`crates/stray` has no lane" in orc_package_refusal(pkg / "src/x.rs", manifest, home)


def test_whole_repo_lane_owns_unclaimed_package(setup_team):
    _, repo, manifest, home, configure, package = setup_team
    configure({"cli": {"path": "."}, "gitio": {"path": "crates/gitio"}})
    pkg = package(repo, "crates/stray")
    reason = orc_package_refusal(pkg / "src/x.rs", manifest, home)
    assert "`crates/stray`" in reason
    assert "cli" in reason


def test_manifest_orchestrator_owned_package_is_allowed(setup_team):
    _, repo, manifest, home, configure, package = setup_team
    configure({"cli": {"path": "."}}, ["crates/orcpkg"])
    pkg = package(repo, "crates/orcpkg")
    assert orc_package_refusal(pkg / "src/x.rs", manifest, home) is None


@pytest.mark.parametrize("path", ["README", "Cargo.toml", "docs/x.md", "scripts/a.sh"])
def test_root_files_docs_and_scripts_are_allowed(setup_team, path):
    _, repo, manifest, home, _, _ = setup_team
    assert orc_package_refusal(repo / path, manifest, home) is None


def test_outside_team_and_repo_is_allowed(setup_team, tmp_path):
    _, _, manifest, home, _, package = setup_team
    pkg = package(tmp_path, "outside/crates/cli")
    (tmp_path / "outside/.git").mkdir()
    assert orc_package_refusal(pkg / "src/x.rs", manifest, home) is None


def test_jj_workspace_under_team_root(setup_team):
    team, _, manifest, home, _, package = setup_team
    workspace = team / "wo/orc/x"
    (workspace / ".jj").mkdir(parents=True)
    pkg = package(workspace, "crates/cli")
    reason = orc_package_refusal(pkg / "src/main.rs", manifest, home)
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_new_file_in_package_is_refused(setup_team):
    _, repo, manifest, home, _, package = setup_team
    pkg = package(repo, "crates/cli")
    reason = orc_package_refusal(pkg / "new/not-yet.rs", manifest, home)
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_no_repository_marker_is_allowed(setup_team):
    team, _, manifest, home, _, package = setup_team
    pkg = package(team, "scratch/crates/cli")
    assert orc_package_refusal(pkg / "src/x.rs", manifest, home) is None


def test_directory_containing_package_is_refused_in_sorted_order(setup_team):
    _, repo, manifest, home, _, package = setup_team
    package(repo, "crates/gitio")
    package(repo, "crates/cli")
    reason = orc_package_refusal(repo / "crates", manifest, home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_repository_root_containing_package_is_refused(setup_team):
    _, repo, manifest, home, _, package = setup_team
    package(repo, "crates/cli")
    reason = orc_package_refusal(repo, manifest, home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_glob_matching_package_is_refused(setup_team):
    _, repo, manifest, home, _, package = setup_team
    package(repo, "crates/cli")
    reason = orc_package_refusal(repo / "crates/*", manifest, home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_directory_without_package_is_allowed(setup_team):
    _, repo, manifest, home, _, _ = setup_team
    (repo / "docs").mkdir()
    assert orc_package_refusal(repo / "docs", manifest, home) is None


def test_manifest_orchestrator_owned_file_is_allowed(setup_team):
    _, repo, manifest, home, configure, package = setup_team
    configure({"cli": {"path": "crates/cli"}}, ["crates/orcpkg/src/x.rs"])
    pkg = package(repo, "crates/orcpkg")
    assert orc_package_refusal(pkg / "src/x.rs", manifest, home) is None


@pytest.mark.parametrize("manifest_state", ["missing", "bad_toml"])
def test_bad_or_missing_manifest_is_allowed(setup_team, manifest_state):
    _, repo, manifest, home, _, package = setup_team
    pkg = package(repo, "crates/cli")
    if manifest_state == "missing":
        manifest.unlink()
    else:
        manifest.write_text("invalid = [\n")
    try:
        result = orc_package_refusal(pkg / "src/x.rs", manifest, home)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        pytest.fail(f"expected None for {manifest_state} manifest, raised {type(exc).__name__}")
    assert result is None


@pytest.mark.parametrize("team_json_state", ["missing", "unreadable"])
def test_missing_team_json_does_not_name_orc_as_lane(setup_team, team_json_state):
    team, repo, manifest, home, _, package = setup_team
    pkg = package(repo, "crates/cli")
    team_json = team / "team/team.json"
    team_json.unlink()
    if team_json_state == "unreadable":
        team_json.mkdir()
    reason = orc_package_refusal(pkg / "src/x.rs", manifest, home)
    assert reason is not None
    assert "`crates/cli` has no lane" in reason
    assert "lane orc" not in reason
