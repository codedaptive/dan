"""share/codeteam_zone_steps.py alone (D545): the reached zones' integration steps run each distinct command once.
The step builders are fakes; reached_zone_steps is used as it is (a one-line choice between them)."""
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
spec = importlib.util.spec_from_file_location("codeteam_zone_steps", ROOT / "share" / "codeteam_zone_steps.py")
module = importlib.util.module_from_spec(spec)
dont_write_bytecode = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
finally:
    sys.dont_write_bytecode = dont_write_bytecode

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
