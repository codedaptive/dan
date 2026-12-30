import os
from pathlib import Path

from dan.program.landing import open_landing


def test_feature_stores_follow_active_team_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    manifests = []
    for name in ("a", "b"):
        root = tmp_path / name
        root.mkdir()
        manifest = root / "team.toml"
        manifest.write_text(f'repo = "{root}"\nworktree_root = "{root}"\n[land]\nenabled = true\nv55 = true\n')
        manifests.append(manifest)

    with ports.manifest_scope(manifests[0]):
        team_a = ports.team(manifests[0])
        ports.features.cut("parent")
        ports.features.cut("child-a", parent="parent", group="app")
        ports.feature_results.result("child", "rev-a", {"producer": "a"})
        assert ports.feature_results.evaluate("child", "rev-a", {"producer": "a"})

    with ports.manifest_scope(manifests[1]):
        team_b = ports.team(manifests[1])
        assert team_b.root != team_a.root
        assert not ports.feature_results.evaluate("child", "rev-a", {"producer": "a"})
        ports.features.cut("parent")
        ports.features.cut("child-b", parent="parent", group="web")
        assert [child.id for child in ports.features.feature("parent").children] == ["child-b"]
        ports.feature_results.result("child", "rev-b", {"producer": "b"})

    with ports.manifest_scope(manifests[0]):
        ports.team(manifests[0])
        assert [child.id for child in ports.features.feature("parent").children] == ["child-a"]
        assert ports.feature_results.evaluate("child", "rev-a", {"producer": "a"})
        assert not ports.feature_results.evaluate("child", "rev-b", {"producer": "b"})
