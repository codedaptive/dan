# codechi:test zit
"""Snapshot keeps ignored tracked content under inherited Git pathspec modes."""

from dan.program.zone import zone_ports
from dan.zone.snapshot import snapshot


def test_snapshot_ignores_literal_pathspec_environment(literal_pathspec_checkout, monkeypatch):
    checkout, head_tree = literal_pathspec_checkout
    (checkout / "Package.resolved").write_text("modified\n", encoding="utf-8")
    baseline_tree, _ = snapshot(checkout, ports=zone_ports())
    monkeypatch.setenv("GIT_LITERAL_PATHSPECS", "1")
    literal_tree, _ = snapshot(checkout, ports=zone_ports())
    assert literal_tree == baseline_tree
    assert literal_tree == head_tree
