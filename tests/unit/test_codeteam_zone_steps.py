"""share/codeteam_zone_steps.py alone (D545): the reached zones' integration steps run each distinct command once.
The step builders are fakes (rit_steps is real in the owner-tie test); reached_zone_steps is used as it is (a one-line
choice between them)."""
from types import SimpleNamespace

import pytest

import codeteam_zone_steps as module

# Moot, Orc-Moot #4590: PersistenceKit owns packages/libs/SQLCipher (D269), and the packages/libs/* glob makes that
# folder the SQLCipher zone too, so both zones' steps name the same command.
FOLDERS = {"PersistenceKit": ["packages/kits/PersistenceKit", "packages/libs/SQLCipher"],
           "SQLCipher": ["packages/libs/SQLCipher"], "VaultKit": ["packages/kits/VaultKit"]}


def zone_tests(team, tree, zone, cls, group, files):
    return [(f"tests {zone} ({folder})", f"make zone-test-one DIR={folder} CLASS={cls}") for folder in FOLDERS[zone]]


def steps(zones, repo_steps=()):
    team = SimpleNamespace(c=lambda key, default: default, zones=FOLDERS)
    unused = lambda *args, **kwargs: []
    return module.zone_steps(team, "/tree", zones, ["packages/libs/SQLCipher/x.c"], in_scope=unused,
                             zone_tests=zone_tests, test_folders=unused, rit_roots=unused, lane_rec=unused,
                             lane_test_key=unused, repo_integration_steps=lambda *args, **kwargs: list(repo_steps),
                             zone_tool="zone-tool", test_template="")


def test_zone_steps_without_lane_test_key():
    team = SimpleNamespace(c=lambda key, default: default, zones=FOLDERS)
    unused = lambda *args, **kwargs: []
    assert module.zone_steps(
        team, "/tree", ["VaultKit"], ["packages/libs/SQLCipher/x.c"], in_scope=unused,
        zone_tests=zone_tests, test_folders=unused, rit_roots=unused, lane_rec=unused,
        repo_integration_steps=unused, zone_tool="zone-tool", test_template=""
    ) == [("tests VaultKit (packages/kits/VaultKit)",
           "make zone-test-one DIR=packages/kits/VaultKit CLASS=land")]


def test_a_folder_two_reached_zones_own_runs_once_under_the_first_zone_s_name():
    assert steps(["PersistenceKit", "SQLCipher", "VaultKit"]) == [
        ("tests PersistenceKit (packages/kits/PersistenceKit)", "make zone-test-one DIR=packages/kits/PersistenceKit CLASS=land"),
        ("tests PersistenceKit (packages/libs/SQLCipher)", "make zone-test-one DIR=packages/libs/SQLCipher CLASS=land"),
        ("tests VaultKit (packages/kits/VaultKit)", "make zone-test-one DIR=packages/kits/VaultKit CLASS=land")]


def test_the_shared_folder_keeps_the_zone_that_reaches_it_first():
    assert steps(["SQLCipher", "PersistenceKit"]) == [
        ("tests SQLCipher (packages/libs/SQLCipher)", "make zone-test-one DIR=packages/libs/SQLCipher CLASS=land"),
        ("tests PersistenceKit (packages/kits/PersistenceKit)", "make zone-test-one DIR=packages/kits/PersistenceKit CLASS=land")]


def test_repo_integration_steps_follow_and_a_repeated_one_runs_once():
    repo = [("integration tests (tests/integration)", "python3 -m pytest -q tests/integration")] * 2
    assert steps(["VaultKit"], repo) == [
        ("tests VaultKit (packages/kits/VaultKit)", "make zone-test-one DIR=packages/kits/VaultKit CLASS=land"),
        ("integration tests (tests/integration)", "python3 -m pytest -q tests/integration")]


@pytest.mark.parametrize("zones, expected", [
    pytest.param({"A": ["pkg"], "B": ["pkg"], "C": ["other"]},
                 ["zit A", "zit B"], id="longest-tie"),
    pytest.param({"X": ["pkg"], "A": ["pkg"], "B": ["pkg"]},
                 ["zit A", "zit B"], id="three-tie"),
    pytest.param({"A": ["."], "B": ["other"]},
                 ["zit A", "rits B (ccjin)"], id="single-dot-owner"),
    pytest.param({"A": ["."], "B": ["pkg"]},
                 ["rits A (ccjin)", "zit B"], id="longest-owner"),
    pytest.param({"A": ["."], "B": ["."]},
                 ["zit A", "zit B"], id="dot-tie"),
])
def test_zone_steps_changed_owner_ties(zones, expected):
    team = SimpleNamespace(c=lambda key, default: "rit" if key == "rit_selector" else default, zones=zones)
    result = module.zone_steps(
        team, "/tree", ["A", "B"], ["pkg/x.py"],
        in_scope=lambda path, entry: entry in (".", "") or path == entry or path.startswith(entry + "/"),
        zone_tests=lambda team, tree, zone, cls, group, files: [(f"zit {zone}", f"zit-command-{zone}")],
        test_folders=lambda *args: [], rit_roots=lambda *args: [],
        lane_rec=lambda team, zone: {"jin_checks": {"integration": ["r"]}}, lane_test_key=lambda zone, group: zone,
        repo_integration_steps=lambda *args, **kwargs: [], zone_tool="zone-tool", test_template="")
    assert [name for name, command in result] == expected
