import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
SHARE = str(Path(__file__).resolve().parents[2] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)

import codeteam_zone_steps
from codeteam_rit_steps import rit_steps


def rit_steps_case(lane, selector="rit_", roots=("a/tests",),
                   template="make zone-test-one DIR={dir} CLASS={cls}", omit_lane_test_key=False,
                   forbid_zone_tests=False):
    values = {"test": template}
    team = SimpleNamespace(c=lambda key, default=None: values.get(key, default))

    def zone_tests(*args, **kwargs):
        if forbid_zone_tests:
            raise AssertionError("zone_tests must not be called")
        return [("zit", "zit")]

    lane_key = {} if omit_lane_test_key else {"lane_test_key": lambda zone, group: f"key {zone} {group}"}
    return rit_steps(team, "/tree", "cli", selector, ["x.py"], zone_tests=zone_tests,
                     test_folders=lambda team, tree, zone, group, files: list(roots),
                     rit_roots=lambda tree, folders, selector: folders, lane_rec=lambda team, zone: lane,
                     zone_tool="zt", test_template="unused", **lane_key)


FOLDERS = {"PersistenceKit": ["packages/kits/PersistenceKit", "packages/libs/SQLCipher"],
           "SQLCipher": ["packages/libs/SQLCipher"], "VaultKit": ["packages/kits/VaultKit"]}


def zone_tests(team, tree, zone, cls, group, files):
    return [(f"tests {zone} ({folder})", f"make zone-test-one DIR={folder} CLASS={cls}") for folder in FOLDERS[zone]]


def zone_team():
    return SimpleNamespace(c=lambda key, default: default, zones=FOLDERS)


unused = lambda *args, **kwargs: []


def zone_steps_case(zones, repo_steps=()):
    return codeteam_zone_steps.zone_steps(zone_team(), "/tree", zones, ["packages/libs/SQLCipher/x.c"], in_scope=unused,
                                          zone_tests=zone_tests, test_folders=unused, rit_roots=unused, lane_rec=unused,
                                          lane_test_key=unused, repo_integration_steps=lambda *args, **kwargs: list(repo_steps),
                                          zone_tool="zone-tool", test_template="")
