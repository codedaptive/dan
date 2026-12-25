# codechi:test zit
"""Committed manifests and sparse folders."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import index
from dan.landing.review import change_layers
from dan.testing.landing_folders import folder_case


@pytest.fixture
def case():
    ports = folder_case()
    team = RequestTeam(ports)
    team.zones = {"app": ["."]}
    return team, ports


@pytest.mark.parametrize("broken", [False, True])
def test_index_symlink_selects_folder_even_if_broken(case, broken):
    team, ports = case
    target = team.root / "target"
    if not broken:
        ports.files.ensure_folder(target)
    ports.files.symlink(team.root / ".codegraph", target)
    assert index.index_root(ports, team, team.root) == team.root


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
