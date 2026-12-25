# codechi:test zit
"""Snapshot keeps ignored tracked content under inherited Git pathspec modes."""

import os
import subprocess

from dan.program.zone import zone_ports
from dan.zone.snapshot import snapshot


def test_snapshot_ignores_literal_pathspec_environment(tmp_path, monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.delenv("ZONE_HASH_IGNORE", raising=False)
    for name, value in {
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }.items():
        monkeypatch.setenv(name, value)
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    monkeypatch.chdir(checkout)
    (checkout / "Package.resolved").write_text("committed\n", encoding="utf-8")
    (checkout / "other.txt").write_text("other\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "."), ("commit", "-qm", "fixture")):
        subprocess.run(["git", *args], check=True, capture_output=True, timeout=20)
    head_tree = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True, timeout=20).strip()
    (checkout / "Package.resolved").write_text("modified\n", encoding="utf-8")
    baseline_tree, _ = snapshot(checkout, ports=zone_ports())
    monkeypatch.setenv("GIT_LITERAL_PATHSPECS", "1")
    literal_tree, _ = snapshot(checkout, ports=zone_ports())
    assert literal_tree == baseline_tree
    assert literal_tree == head_tree
