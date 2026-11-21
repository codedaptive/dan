"""Route package writes under the coordinator contract for R-41 item 2; a ZIT: real folders and a manifest."""
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest


HOOKS = Path(__file__).resolve().parents[3] / "share/claude-hooks"


@pytest.fixture
def setup_team(tmp_path, monkeypatch):
    team = tmp_path / "team-product"
    repo = tmp_path / "repo"
    (team / "team").mkdir(parents=True)
    (repo / ".git").mkdir(parents=True)
    manifest = tmp_path / "product.toml"
    home = tmp_path / "codeteam"
    manifest.write_text(
        f"product = {json.dumps('product')}\n"
        f"worktree_root = {json.dumps(str(team))}\n"
        f"repo = {json.dumps(str(repo))}\n"
    )
    state = types.SimpleNamespace(
        lanes={"cli": {"path": "crates/cli"}, "gitio": {"path": "crates/gitio"}},
        owners={"crates/cli": "cli", "crates/gitio": "gitio"},
        orchestrator_owned=set(), loads=[], queries=[],
    )
    fake = types.ModuleType("lane_walls")
    fake.ORCHESTRATOR = "orchestrator"

    class Walls:
        def __init__(self, lane, manifest):
            self.lane = lane
            self.lanes = state.lanes
            self.manifest = manifest

        def orchestrator_owned(self, rel):
            # load_walls reads orchestrator_owns only when given a manifest; the set catches regressions.
            return self.manifest is not None and rel in state.orchestrator_owned

    def load_walls(**kwargs):
        state.loads.append(kwargs)
        return Walls(kwargs["lane"], kwargs.get("manifest"))

    def refused_by(rel, walls):
        state.queries.append(rel)
        return fake.ORCHESTRATOR if walls.orchestrator_owned(rel) else state.owners.get(rel)

    fake.Walls = Walls
    fake.load_walls = load_walls
    fake.refused_by = refused_by
    monkeypatch.setitem(sys.modules, "lane_walls", fake)
    monkeypatch.syspath_prepend(str(HOOKS))
    spec = importlib.util.spec_from_file_location("orc_package_refusal_zut", HOOKS / "orc_package_refusal.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def package(root, name):
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "Cargo.toml").touch()
        return folder

    return types.SimpleNamespace(team=team, repo=repo, manifest=manifest, home=home, state=state,
                                 package=package, refuse=module.orc_package_refusal)


def test_load_walls_receives_orc_arguments(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    t.refuse(pkg / "src/main.rs", t.manifest, t.home)
    assert t.state.loads == [{"lane": "orc", "zone": ".", "owns": (),
                              "team_json": t.team / "team/team.json",
                              "codeteam_home": t.home}]


def test_refused_by_lane_is_named(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    t.state.owners["crates/cli/src/main.rs"] = "tools"
    reason = t.refuse(pkg / "src/main.rs", t.manifest, t.home)
    assert "`crates/cli`" in reason
    assert "tools" in reason


def test_file_owner_is_asked_before_package_owner(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    t.state.owners["crates/cli/src/main.rs"] = "tools"
    reason = t.refuse(pkg / "src/main.rs", t.manifest, t.home)
    assert "tools" in reason
    assert t.state.queries[0] == "crates/cli/src/main.rs"


def test_orchestrator_answer_falls_through_to_whole_repo_lane(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/stray")
    t.state.owners.update({"crates/stray/src/x.rs": "orchestrator", "crates/stray": "orchestrator"})
    t.state.lanes = {"cli": {"path": "."}, "gitio": {"path": "crates/gitio"}}
    reason = t.refuse(pkg / "src/x.rs", t.manifest, t.home)
    assert "`crates/stray`" in reason
    assert "cli" in reason


def test_orchestrator_answer_without_lane_reports_no_lane(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/stray")
    t.state.owners.update({"crates/stray/src/x.rs": "orchestrator", "crates/stray": "orchestrator"})
    assert "`crates/stray` has no lane" in t.refuse(pkg / "src/x.rs", t.manifest, t.home)


@pytest.mark.parametrize("owned", ["crates/cli", "crates/cli/src/x.rs"])
def test_orchestrator_owned_file_or_package_is_refused(setup_team, owned):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    t.state.orchestrator_owned.add(owned)
    assert t.refuse(pkg / "src/x.rs", t.manifest, t.home) == (
        "`crates/cli` is a code package folder, lane cli's (R-41): the orc zone holds only "
        "root files, docs, manifests and scripts; send the change to lane cli"
    )


def test_orchestrator_owned_non_package_path_is_allowed(setup_team):
    t = setup_team
    t.state.orchestrator_owned.add("scripts/a.sh")
    assert t.refuse(t.repo / "scripts/a.sh", t.manifest, t.home) is None


def test_fallback_whole_repo_lane_never_names_orc(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/stray")
    t.state.lanes = {"orc": {"path": "."}}
    reason = t.refuse(pkg / "src/x.rs", t.manifest, t.home)
    assert "`crates/stray` has no lane" in reason
    assert "lane orc" not in reason


def test_refused_by_own_lane_never_names_orc(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/stray")
    t.state.lanes = {"orc": {"path": "."}}
    t.state.owners["crates/stray/src/x.rs"] = "orc"
    reason = t.refuse(pkg / "src/x.rs", t.manifest, t.home)
    assert "`crates/stray` has no lane" in reason
    assert "lane orc" not in reason


@pytest.mark.parametrize("path", ["README", "Cargo.toml", "docs/x.md", "scripts/a.sh"])
def test_root_files_docs_and_scripts_are_allowed(setup_team, path):
    t = setup_team
    assert t.refuse(t.repo / path, t.manifest, t.home) is None


def test_outside_team_and_repo_is_allowed(setup_team, tmp_path):
    t = setup_team
    pkg = t.package(tmp_path, "outside/crates/cli")
    (tmp_path / "outside/.git").mkdir()
    assert t.refuse(pkg / "src/x.rs", t.manifest, t.home) is None


@pytest.mark.parametrize("package_marker, path, expected", [
    ("packages/widget", "packages/widget/src/lib.rs", ("packages/widget", "Widget")),
    ("", "Cargo.toml", None),
])
def test_work_order_tree_without_git_marker(setup_team, package_marker, path, expected):
    t = setup_team
    top = t.team / "wo/orc/change"
    top.mkdir(parents=True)
    if package_marker:
        t.package(top, package_marker)
        t.state.lanes["Widget"] = {"path": "packages/widget"}
        t.state.owners["packages/widget"] = "Widget"
        t.state.owners["packages/widget/src/lib.rs"] = "Widget"
    else:
        (top / "Cargo.toml").touch()
    reason = t.refuse(top / path, t.manifest, t.home)
    if expected is None:
        assert reason is None
    else:
        assert all(token in reason for token in expected)


def test_jj_workspace_under_team_root(setup_team):
    t = setup_team
    workspace = t.team / "wo/orc/x"
    (workspace / ".jj").mkdir(parents=True)
    pkg = t.package(workspace, "crates/cli")
    reason = t.refuse(pkg / "src/main.rs", t.manifest, t.home)
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_new_file_in_package_is_refused(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    reason = t.refuse(pkg / "new/not-yet.rs", t.manifest, t.home)
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_file_without_repository_marker_is_refused(setup_team):
    t = setup_team
    pkg = t.package(t.team, "scratch/crates/cli")
    reason = t.refuse(pkg / "src/x.rs", t.manifest, t.home)
    assert reason is not None
    assert "crates/cli" in reason
    assert "has no lane" in reason


def test_directory_without_repository_marker_holding_package_is_refused(setup_team):
    t = setup_team
    t.package(t.team, "scratch/crates/cli")
    reason = t.refuse(t.team / "scratch", t.manifest, t.home)
    assert reason is not None
    assert "crates/cli" in reason
    assert "has no lane" in reason


def test_directory_above_jj_workspace_uses_workspace_relative_owner(setup_team):
    t = setup_team
    workspace = t.team / "wo/orc/x"
    (workspace / ".jj").mkdir(parents=True)
    t.package(workspace, "crates/cli")
    reason = t.refuse(t.team / "wo", t.manifest, t.home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_workspace_root_marker_is_not_a_package_when_searching_parent(setup_team):
    t = setup_team
    workspace = t.team / "wo/orc/y"
    (workspace / ".jj").mkdir(parents=True)
    (workspace / "Cargo.toml").touch()
    assert t.refuse(t.team / "wo", t.manifest, t.home) is None


def test_parent_of_team_and_repo_is_allowed(setup_team):
    t = setup_team
    t.package(t.team, "scratch/crates/cli")
    assert t.refuse(t.team.parent, t.manifest, t.home) is None


def test_skipped_directory_with_marker_itself_is_refused(setup_team):
    t = setup_team
    t.package(t.repo, "crates/target")
    reason = t.refuse(t.repo / "crates", t.manifest, t.home)
    assert reason is not None
    assert "`crates/target`" in reason


def test_deeper_package_beneath_skipped_directory_is_not_searched(setup_team):
    t = setup_team
    t.package(t.repo, "crates/target/sub")
    assert t.refuse(t.repo / "crates", t.manifest, t.home) is None


def test_directory_containing_package_is_refused_in_sorted_order(setup_team):
    t = setup_team
    t.package(t.repo, "crates/gitio")
    t.package(t.repo, "crates/cli")
    reason = t.refuse(t.repo / "crates", t.manifest, t.home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_repository_root_containing_package_is_refused(setup_team):
    t = setup_team
    t.package(t.repo, "crates/cli")
    reason = t.refuse(t.repo, t.manifest, t.home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_glob_matching_package_is_refused(setup_team):
    t = setup_team
    t.package(t.repo, "crates/cli")
    reason = t.refuse(t.repo / "crates/*", t.manifest, t.home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_glob_in_nonfinal_component_is_refused(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    (pkg / "src").mkdir()
    (pkg / "src/main.rs").touch()
    reason = t.refuse(t.repo / "crates/*/src/main.rs", t.manifest, t.home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_unmatched_glob_is_judged_as_literal_path(setup_team):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    (pkg / "src").mkdir()
    reason = t.refuse(t.repo / "crates/cli/src/*.zz", t.manifest, t.home)
    assert reason is not None
    assert "`crates/cli`" in reason
    assert "cli" in reason.replace("`crates/cli`", "")


def test_directory_without_package_is_allowed(setup_team):
    t = setup_team
    (t.repo / "docs").mkdir()
    assert t.refuse(t.repo / "docs", t.manifest, t.home) is None


@pytest.mark.parametrize("manifest_state", ["missing", "bad_toml"])
def test_bad_or_missing_manifest_is_allowed(setup_team, manifest_state):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    if manifest_state == "missing":
        t.manifest.unlink()
    else:
        t.manifest.write_text("invalid = [\n")
    assert t.refuse(pkg / "src/x.rs", t.manifest, t.home) is None
