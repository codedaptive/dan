# codechi:test rit
"""Route package writes using real folders and a manifest with fake lane walls."""
import json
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
    from dan.hooks.zone_guard import orc_package_refusal as module
    from dan.hooks.session import Session
    from dan.testing.hooks import tree_inputs
    monkeypatch.setattr(module, "lane_walls", fake)

    def refuse(*args, **kwargs):
        ctx = Session(**tree_inputs(tmp_path))
        ctx.load_walls = load_walls
        return module.orc_package_refusal(ctx, *args, **kwargs)

    def package(root, name):
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "Cargo.toml").touch()
        return folder

    return types.SimpleNamespace(team=team, repo=repo, manifest=manifest, home=home, state=state,
                                 package=package, refuse=refuse)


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


# Each row: the files made under tmp_path (a name ending in "/" is a folder), the path judged
# (under tmp_path), and the tokens its refusal holds, or None when the path is allowed.
@pytest.mark.parametrize("made,target,expected", [
    pytest.param([], "repo/README", None, id="root_file"),
    pytest.param([], "repo/Cargo.toml", None, id="root_cargo_toml"),
    pytest.param(["outside/.git/", "outside/crates/cli/Cargo.toml"], "outside/crates/cli/src/x.rs", None,
                 id="outside_team_and_repo"),
    pytest.param(["team-product/wo/orc/change/Cargo.toml"], "team-product/wo/orc/change/Cargo.toml", None,
                 id="work_order_root_marker"),
    pytest.param(["team-product/wo/orc/x/crates/cli/Cargo.toml"],
                 "team-product/wo/orc/x/crates/cli/src/main.rs", ("`crates/cli` is a code package folder", "lane cli's"),
                 id="work_order_under_team_root"),
    pytest.param(["repo/crates/cli/Cargo.toml"], "repo/crates/cli/new/not-yet.rs", ("`crates/cli` is a code package folder", "lane cli's"),
                 id="new_file_in_package"),
    pytest.param(["team-product/scratch/crates/cli/Cargo.toml"], "team-product/scratch/crates/cli/src/x.rs",
                 ("`scratch/crates/cli` has no lane",), id="file_without_repository_marker"),
    pytest.param(["team-product/scratch/crates/cli/Cargo.toml"], "team-product/scratch",
                 ("`scratch/crates/cli` has no lane",), id="directory_without_repository_marker_holding_package"),
    pytest.param(["team-product/wo/orc/x/crates/cli/Cargo.toml"], "team-product/wo",
                 ("`crates/cli` is a code package folder", "lane cli's"), id="directory_above_work_order"),
    pytest.param(["team-product/wo/orc/y/Cargo.toml"], "team-product/wo", None,
                 id="workspace_root_marker_is_not_a_package"),
    pytest.param(["team-product/scratch/crates/cli/Cargo.toml"], "", None, id="parent_of_team_and_repo"),
    pytest.param(["repo/crates/target/Cargo.toml"], "repo/crates", ("`crates/target`",),
                 id="skipped_directory_with_marker_itself"),
    pytest.param(["repo/crates/target/sub/Cargo.toml"], "repo/crates", None,
                 id="deeper_package_beneath_skipped_directory"),
    pytest.param(["repo/crates/gitio/Cargo.toml", "repo/crates/cli/Cargo.toml"], "repo/crates",
                 ("`crates/cli` is a code package folder", "lane cli's"), id="directory_containing_packages_in_sorted_order"),
    pytest.param(["repo/crates/cli/Cargo.toml"], "repo", ("`crates/cli` is a code package folder", "lane cli's"),
                 id="repository_root_containing_package"),
    pytest.param(["repo/crates/cli/Cargo.toml"], "repo/crates/*", ("`crates/cli` is a code package folder", "lane cli's"),
                 id="glob_matching_package"),
    pytest.param(["repo/crates/cli/Cargo.toml", "repo/crates/cli/src/main.rs"], "repo/crates/*/src/main.rs",
                 ("`crates/cli` is a code package folder", "lane cli's"), id="glob_in_nonfinal_component"),
    pytest.param(["repo/crates/cli/Cargo.toml", "repo/crates/cli/src/"], "repo/crates/cli/src/*.zz",
                 ("`crates/cli` is a code package folder", "lane cli's"), id="unmatched_glob_judged_as_literal_path"),
    pytest.param(["repo/docs/"], "repo/docs", None, id="directory_without_package"),
])
def test_orc_package_refusal(setup_team, tmp_path, made, target, expected):
    t = setup_team
    for name in made:
        path = tmp_path / name
        if name.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
    reason = t.refuse(tmp_path / target, t.manifest, t.home)
    if expected is None:
        assert reason is None
    else:
        assert all(token in reason for token in expected), reason


@pytest.mark.parametrize("root,team_name,use_repo,expected", [
    pytest.param(None, "team-product", False, "`scratch/crates/cli`", id="stem-team-root"),
    pytest.param("", "team-product", False, "`scratch/crates/cli`", id="empty-root-default"),
    pytest.param("", "product-team", True, "crates/cli", id="empty-root-repo"),
    pytest.param("rel/team", "rel/team", False, "`scratch/crates/cli`", id="relative-root"),
])
def test_orc_package_refusal_manifest_root(tmp_path, root, team_name, use_repo, expected):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.hooks.session import Session
    from dan.hooks.zone_guard.orc_package_refusal import orc_package_refusal
    from dan.testing.hooks import tree_inputs

    team = tmp_path / ("devlop" if not root else "") / team_name
    team.mkdir(parents=True)
    repo = tmp_path / "repo"
    if use_repo or root:
        (repo / ".git").mkdir(parents=True)
    package = (repo if use_repo else team / "scratch") / "crates/cli"
    package.mkdir(parents=True)
    (package / "Cargo.toml").touch()
    manifest = tmp_path / "product.toml"
    manifest.write_text('product = "product"\n' + ('' if root is None else f'worktree_root = {json.dumps(root)}\n')
                        + (f'repo = {json.dumps(str(repo))}\n' if use_repo or root else ''))
    ctx = Session(**tree_inputs(tmp_path, {"HOME": str(tmp_path)}, cwd=str(team),
                                files=FakeFiles(clock=FakeClock(), home=tmp_path)))
    reason = orc_package_refusal(ctx, package / "src/x.rs", manifest, tmp_path / "codeteam")
    if expected is None:
        assert reason is None
    else:
        assert reason is not None and expected in reason


def test_orc_package_refusal_with_real_walls(tmp_path, monkeypatch):
    from dan.hooks.zone_guard.orc_package_refusal import orc_package_refusal
    from dan.hooks.session import Session
    from dan.testing.hooks import tree_inputs

    team = tmp_path / "team-product"
    scratch = team / "scratch"
    package = scratch / "crates/cli"
    package.mkdir(parents=True)
    (package / "Cargo.toml").touch()
    manifest = tmp_path / "product.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(team))}\n")
    reason = orc_package_refusal(Session(**tree_inputs(tmp_path)), package / "src/x.rs", manifest, tmp_path / "codeteam")
    assert "`scratch/crates/cli` has no lane" in reason


def test_work_order_tree_without_git_marker(setup_team):
    t = setup_team
    top = t.team / "wo/orc/change"
    t.package(top, "packages/widget")
    t.state.lanes["Widget"] = {"path": "packages/widget"}
    t.state.owners["packages/widget"] = "Widget"
    t.state.owners["packages/widget/src/lib.rs"] = "Widget"
    reason = t.refuse(top / "packages/widget/src/lib.rs", t.manifest, t.home)
    assert "packages/widget" in reason
    assert "Widget" in reason


@pytest.mark.parametrize("manifest_state", ["missing", "bad_toml"])
def test_bad_or_missing_manifest_is_allowed(setup_team, manifest_state):
    t = setup_team
    pkg = t.package(t.repo, "crates/cli")
    if manifest_state == "missing":
        t.manifest.unlink()
    else:
        t.manifest.write_text("invalid = [\n")
    assert t.refuse(pkg / "src/x.rs", t.manifest, t.home) is None
