import sys
from pathlib import Path
from types import SimpleNamespace


import dan.integration.zone_steps as codeteam_zone_steps
from dan.integration.rit_steps import rit_steps


def rit_steps_case(lane, selector="rit_", roots=("a/tests",), manifest=None,
                   template="make zone-test-one DIR={dir} CLASS={cls}"):
    values = {"test": template}
    team = SimpleNamespace(m=manifest or {}, c=lambda key, default=None: values.get(key, default))

    return rit_steps(team, "/tree", "cli", selector, ["x.py"], find_tool=lambda name: (name, []),
                     test_folders=lambda team, tree, zone, group, files: list(roots),
                     rit_roots=lambda tree, folders, selector: folders, lane_rec=lambda team, zone: lane,
                     test_template="unused")


FOLDERS = {"PersistenceKit": ["packages/kits/PersistenceKit", "packages/libs/SQLCipher"],
           "SQLCipher": ["packages/libs/SQLCipher"], "VaultKit": ["packages/kits/VaultKit"]}


def zone_tests(team, tree, zone, cls, group, files):
    return [(f"tests {zone} ({folder})", f"make zone-test-one DIR={folder} CLASS={cls}") for folder in FOLDERS[zone]]


def zone_team():
    return SimpleNamespace(c=lambda key, default: default, zones=FOLDERS)


unused = lambda *args, **kwargs: []


def zone_steps_case(zones, repo_steps=()):
    return codeteam_zone_steps.zone_steps(zone_team(), "/tree", zones, ["packages/libs/SQLCipher/x.c"], find_tool=lambda name: (name, []), in_scope=unused,
                                          zone_tests=zone_tests, test_folders=unused, rit_roots=unused, lane_rec=unused,
                                          lane_test_key=unused, repo_integration_steps=lambda *args, **kwargs: list(repo_steps),
                                          zone_tool="zone-tool", test_template="")
