# codechi:test zit
"""Landing uses the guard's lane and named folder when selecting governed documents."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.docs_pass import assessment
from dan.paths.walls import Walls
from dan.testing.landing_folders import memory


@pytest.mark.parametrize("lane,zone,paths,expected", [
    ({"glob": "apps/*"}, "mootx01", ["apps/mootx01"], "apps/mootx01"),
    ({"name": "tooling", "path": ".", "owns": ["tools"]}, "tooling", ["tools"], "."),
])
def test_guard_uses_manifest_or_expanded_folder(lane, zone, paths, expected):
    ports = memory()
    root = ports.here.parent
    team = SimpleNamespace(m={"lanes": [lane]}, zones={zone: paths}, root=root, manifest=root / "team.toml")
    ports.load_walls = Mock()
    assert assessment.guard_walls(ports, team, zone) is ports.load_walls.return_value
    ports.load_walls.assert_called_once_with(lane=zone, zone=expected, owns=lane.get("owns", []),
                                              team_json=root / "team/team.json", codeteam_home=root,
                                              manifest=team.manifest)


@pytest.mark.parametrize("zone,path,owned", [
    ("mootx01", "apps/mootx01", ["docs/reference/INSTALLER_INTERFACE.md"]),
    ("moot-mgr", "apps/moot-mgr", []),
    ("aria-mcp-server", "A", ["docs/reference/ARIA_MCP_SERVER_SPEC.md", "ARIAMCPSERVER_INTERFACE.md"]),
])
def test_only_source_documents_owned_by_the_zone(monkeypatch, zone, path, owned):
    ports = memory()
    walls = Walls(zone, path, (), {"aria-mcp-server": {"path": "A"}}, {"INSTALLER": "apps/mootx01"})
    monkeypatch.setattr(assessment, "guard_walls", Mock(return_value=walls))
    tracked = ["docs/reference/INSTALLER_INTERFACE.md", "docs/_public/reference/INSTALLER_INTERFACE.md",
               "docs/reference/ARIA_MCP_SERVER_SPEC.md", "ARIAMCPSERVER_INTERFACE.md", "README.md"]
    out = Mock(return_value="\n".join(tracked))
    monkeypatch.setattr(assessment, "out", out)
    assert assessment.zone_docs(ports, object(), "/tree", zone) == owned
    out.assert_called_once_with(ports, "/tree", "ls-files")


def test_explicit_document_levels_combine_flags_and_commit_messages(monkeypatch):
    ports = memory()
    log = Mock(return_value="Doc-Level: major\nDoc-Level: guide.md patch\nDoc-Level: other.md minor\n")
    monkeypatch.setattr(assessment, "out", log)
    rec = {"doc_level": [{"doc": "guide.md", "level": "minor"}, {"level": "patch"}]}
    assert assessment.stated_levels(ports, SimpleNamespace(repo="/repo"), "base", "tip", rec) == (
        {"guide.md": "minor", "other.md": "minor"}, "major")
    log.assert_called_once_with(ports, "/repo", "log", "--no-merges", "--format=%B", "base..tip")


@pytest.mark.parametrize("change,manual,expected", [
    ("removed", False, "major"), ("changed", False, "major"), ("added", False, "minor"),
    (None, False, "patch"), ("removed", True, "hand"),
])
def test_spec_and_interface_share_bump_and_keep_hand_versions(monkeypatch, change, manual, expected):
    ports = memory()
    pair = ["SPEC.md", "INTERFACE.md"]

    def read(p, repo, op, ref, check):
        assert op == "show" and not check
        version = "2" if manual and ref == "tip:SPEC.md" else "1"
        return SimpleNamespace(stdout="" if ref.endswith("plain.md") else f"---\nversion: {version}.0.0\n---\n")

    monkeypatch.setattr(assessment, "git", read)
    api = {change: ["public"]} if change else {}
    assert assessment.judged_docs(ports, SimpleNamespace(repo="/repo"), "old", "tip",
                                  ["SPEC.md", "plain.md", "docs/_public/guide.md"], pair, {}, None, api) == (
        dict.fromkeys(pair, expected), pair)
