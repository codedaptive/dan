"""Committed manifests, sparse folders and the local declaration fallback."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.api_delta import declarations
from dan.landing.folders import index, paths
from dan.landing.review import change_layers
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case()
    team = RequestTeam(ports)
    team.zones = {"app": ["."]}
    return team, ports


@pytest.mark.parametrize("enabled", [True, False])
def test_missing_graph_uses_declaration_fallback_once(case, monkeypatch, enabled, capsys):
    team, ports = case
    team.m = {"land": {"codegraph": enabled}}
    ports.graph = "graph"
    ports.which = Mock(return_value=None)
    monkeypatch.setattr(declarations, "own_base", Mock(return_value="base"))
    diff = "--- a/lib.rs\n+++ b/lib.rs\n@@ -1,2 +0,0 @@\n-pub fn first() {}\n-pub fn second() {}\n"
    monkeypatch.setattr(declarations, "out", Mock(return_value=diff))
    monkeypatch.setattr(declarations, "git", Mock(return_value=SimpleNamespace(stdout="", returncode=1)))
    assert declarations.api_delta(ports, team, {"tree": str(team.repo), "zone": "app"}) == {
        "removed": ["fn first (lib.rs)", "fn second (lib.rs)"], "changed": [], "added": []}
    assert capsys.readouterr().out == ("API delta: codegraph not installed, declarations matched by grep\n" if enabled else "")
    assert ports.which.called == enabled


@pytest.mark.parametrize("broken", [False, True])
def test_index_symlink_selects_folder_even_if_broken(case, broken):
    team, ports = case
    target = team.root / "target"
    if not broken:
        ports.files.ensure_folder(target)
    ports.files.symlink(team.root / ".codegraph", target)
    assert index.index_root(ports, team, team.root) == team.root


@pytest.mark.parametrize("checks", [True, False])
def test_only_tracked_check_covers_expand_paths(case, monkeypatch, checks):
    team, ports = case
    team.zones = {"app": ["tests/unit/x.py"]}
    team.m = {"lanes": [{"name": "app", "path": "app"}]}
    ports.history.file_list = Mock(return_value=["scripts/interface/i.sh", "tests/unit/x.py", "zone/zone.mk"])
    monkeypatch.setattr(paths, "runs_ccjin", Mock(return_value=True))
    monkeypatch.setattr(paths, "cover_paths", Mock(return_value=["scripts/interface", "tests/unit", "zone/zone*", "gone"]))
    selected = paths.zone_folder_paths(ports, team, "app", ["tests/unit/x.py"], at="HEAD",
                                       checks_folder=team.repo if checks else None)
    assert selected == ["tests/unit/x.py"] + (["scripts/interface", "tests/unit", "zone/zone.mk"] if checks else [])


@pytest.mark.parametrize("missing", [True, False])
def test_each_commit_uses_its_own_layer_order_and_ignores_line_moves(case, monkeypatch, missing):
    team, ports = case
    monkeypatch.setattr(change_layers, "published_change", Mock(return_value={"commit": "C", "change_id": "key"}))
    manifests = {"C": {"layers": {"order": ["a", "b"]}}, "C^": {} if missing else {"layers": {"order": ["b", "a"]}}}
    monkeypatch.setattr(change_layers, "manifest_at", lambda p, t, ref: manifests[ref])
    same = {"from": "a", "to": "b", "manifest": "a/file:12"}
    new = same | {"manifest": "b/file:12"}

    def violations(t, ref, manifest, *, ports):
        assert manifest == manifests[ref]
        if not manifest:
            return [], []
        return manifest["layers"]["order"], [same, new] if ref == "C" else [same | {"manifest": "a/file:2"}]

    monkeypatch.setattr(change_layers, "layer_violations", violations)
    order, commit, label, rows = change_layers.change_layer_changes(ports, team, "key")
    assert (order, commit, rows) == (["a", "b"], "C", [same, new] if missing else [new])
    assert "new since C^, change key" in label


@pytest.mark.parametrize("source", ["outside", "missing", "invalid", "committed"])
def test_committed_manifest_never_falls_back_to_disk_inside_repo(case, monkeypatch, source, capsys):
    team, ports = case
    team.m = {"disk": True}
    if source != "outside":
        team.manifest = team.repo / "team.toml"
    git = Mock(return_value=SimpleNamespace(returncode=int(source == "missing"),
                                             stdout="[" if source == "invalid" else "committed = true"))
    monkeypatch.setattr(change_layers, "git", git)
    if source == "invalid":
        with pytest.raises(SystemExit) as error:
            change_layers.manifest_at(ports, team, "C")
        assert error.value.code == 5 and "C:team.toml: not valid TOML" in capsys.readouterr().err
    else:
        expected = {"missing": {}, "outside": team.m, "committed": {"committed": True}}
        assert change_layers.manifest_at(ports, team, "C") == expected[source]
    assert git.called == (source != "outside")
