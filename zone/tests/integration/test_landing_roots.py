# codechi:test zit
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from dan.landing.landing import checks, roots
from dan.landing.landing.checks import zone_tests
from dan.landing.reach.dependencies import reach
from dan.testing.landing_folders import memory, scope_team


class TeamStub:
    def __init__(self, root, lanes, zones, cfg, env=None):
        self.m = {"lanes": lanes, "env": env or {}}
        self.zones = zones
        self.cfg = cfg
        self.root = root
        self.dir = root / "land"
        self.manifest = root / "team.toml"

    def c(self, key, default):
        return self.cfg.get(key, default)


def test_whole_repo_lane_has_no_test_step():
    ports = memory()
    REPO = ports.here.parent
    # The repo root holds a tests folder, so only the whole-repo rule keeps "." from being a test root.
    ports.files.ensure_folder((REPO / "tests"))
    team = TeamStub(
        REPO,
        [{"name": "whole", "path": "."}, {"name": "aria-mcp-server", "path": "A"}],
        {"whole": ["."], "aria-mcp-server": ["A"]},
        {"check": "", "gates": ""},
    )
    assert zone_tests(ports, team, str(REPO), "whole", "full") == []


def test_skipped_owned_folder_is_not_a_landing_step():
    ports = memory()
    REPO = ports.here.parent
    ports.files.ensure_folder((REPO / "A" / "tests" / "live"))
    team = TeamStub(
        REPO,
        [{"name": "A", "path": "A", "owns": ["A/tests/live"]}],
        {"A": ["A", "A/tests/live"]},
        {"skip_tests": ["A/tests/*"], "test": "true"},
    )
    steps = zone_tests(ports, team, str(REPO), "A", "land")
    assert [n for n, _ in steps] == ["tests A (A)"]


def test_an_owned_folder_with_no_package_is_a_wall_not_a_test_root():
    ports = memory()
    tree = ports.here.parent
    ports.files.ensure_folder((tree / "apps" / "moot-mgr"))
    ports.files.ensure_folder((tree / "docs" / "specs" / "moot-mgr"))
    ports.files.ensure_folder((tree / "libs" / "SQLCipher"))
    ports.files.write_text((tree / "libs" / "SQLCipher" / "Package.swift"), "")
    team = TeamStub(
        tree,
        [{"name": "moot-mgr", "path": "apps/moot-mgr", "owns": ["docs/specs/moot-mgr", "libs/SQLCipher"]}],
        {"moot-mgr": ["apps/moot-mgr", "docs/specs/moot-mgr", "libs/SQLCipher"]},
        {},
    )
    assert roots.test_folders(ports, team, tree, "moot-mgr", "unit") == ["apps/moot-mgr", "libs/SQLCipher"]


def write_files(ports, *names):
    for name in names:
        path = Path("/tree") / name
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, "def test_a():\n    assert True\n" if path.suffix == ".py" else "")


def reach_ports():
    ports = memory()
    ports.zone_tool = lambda: None
    for folder in ("src", "caller", "other"):
        ports.files.ensure_folder("/tree/" + folder)
    return ports


def test_glob_test_owner_excludes_other_scopes():
    ports = reach_ports()
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: ["tests/unit", root])
    with patch.object(ports, "zone_tool", return_value=zt):
        assert reach(ports, scope_team(), "/tree", ["tests/unit/land-x.py"]) == ["owner"]


def test_tied_test_owner_reaches_every_tied_zone():
    ports = reach_ports()
    the_team = scope_team()
    the_team.zones["caller"].append("tests/unit/land-*.py")
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: ["tests/unit", root])
    with patch.object(ports, "zone_tool", return_value=zt):
        assert reach(ports, the_team, "/tree", ["tests/unit/land-x.py"]) == ["caller", "owner"]


def test_test_owner_still_reaches_contract_consumer():
    ports = reach_ports()
    the_team = scope_team()
    the_team.cfg["contracts"] = {"tests/unit/land-x.py": ["caller"]}
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: ["tests/unit", root])
    with patch.object(ports, "zone_tool", return_value=zt):
        assert reach(ports, the_team, "/tree", ["tests/unit/land-x.py"]) == ["caller", "owner"]


def test_test_folders_narrows_both_groups_and_adds_rust():
    ports = reach_ports()
    write_files(ports, "kit/Package.swift", "kit/rust/Cargo.toml", "unrelated/Package.swift")
    the_team = scope_team()
    the_team.zones["owner"] = ["kit", "unrelated"]
    scopes = {"kit": ["kit!rust"], "kit/rust": ["kit/rust"], "unrelated": ["unrelated"]}
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: scopes[root])
    with (
        patch.object(roots, "test_folder", return_value=True),
        patch.object(ports, "zone_tool", return_value=zt),
        patch.object(roots, "_kit_crates", side_effect=lambda ports, tree, root: ["kit/rust"] if root == "kit" else []),
    ):
        for group in ("unit", "integration"):
            assert roots.test_folders(ports, the_team, "/tree", "owner", group, ["kit/rust/src/lib.rs"]) == [
                "kit/rust"
            ], group


@pytest.mark.parametrize(
    "file, owned, crates, cause, expected",
    [
        pytest.param("Cargo.lock", ["app", "kit"], ["kit"], None, ["kit"], id="lock"),
        pytest.param("Cargo.toml", ["app", "kit"], ["app", "kit"], None, ["app", "kit"], id="manifest"),
        pytest.param("Cargo.lock", ["app", "kit/sub"], ["kit"], None, ["kit/sub"], id="nested-root"),
        pytest.param("Cargo.lock", ["app", "kit"], None, None, ["app", "kit"], id="unreadable"),
        pytest.param("Cargo.lock", ["app", "kit"], ["kit"], "unplaced-table:workspace", ["kit"], id="placed-with-cause"),
    ],
)
def test_test_folders_reaches_changed_crates(file, owned, crates, cause, expected):
    ports = reach_ports()
    write_files(ports, file, *(f"{root}/Package.swift" for root in owned))
    team = scope_team()
    team.zones["owner"] = owned
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: [root])
    ports.reach_answer = lambda tree, path, base, docs, owners: (
        (None, "unreadable-lock") if crates is None else
        (set().union(*map(owners, crates)), cause) if (path, base) == (file, "B") else (set(), None)
    )
    with (
        patch.object(roots, "test_folder", return_value=True),
        patch.object(ports, "zone_tool", return_value=zt),
        patch.object(roots, "_kit_crates", return_value=[]),
    ):
        assert roots.test_folders(ports, team, "/tree", "owner", "unit", [file], base="B") == expected


def test_test_folders_dependency_document_reaches_no_dependent_root():
    ports = reach_ports()
    """D509 (Orc-Moot #4458): kit/AGENTS.md is kit's, not app's, though app depends on kit; kit's code still is."""
    write_files(ports, "app/Package.swift")
    the_team = scope_team()
    the_team.zones["owner"] = ["app"]
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: ["app", "kit", "scripts"])
    packages = {"/tree/app/Package.swift", "/tree/kit/Package.swift"}
    with (
        patch.object(roots, "test_folder", return_value=True),
        patch.object(ports, "zone_tool", return_value=zt),
        patch.object(roots, "_kit_crates", return_value=[]),
        patch.object(roots, "is_file", lambda self, ports: str(self) in packages),
    ):
        assert roots.test_folders(ports, the_team, "/tree", "owner", "unit", ["kit/AGENTS.md"]) == []
        assert roots.test_folders(ports, the_team, "/tree", "owner", "integration", ["kit/Sources/Kit/a.swift"]) == [
            "app"
        ]
        assert roots.test_folders(ports, the_team, "/tree", "owner", "unit", ["app/AGENTS.md", "kit/AGENTS.md"]) == [
            "app"
        ]
        assert roots.test_folders(ports, the_team, "/tree", "owner", "unit", ["scripts/README.md"]) == ["app"]


def test_test_folders_empty_files_unchanged():
    ports = reach_ports()
    the_team = scope_team()
    the_team.zones["owner"] = ["kit", "unrelated"]
    with patch.object(roots, "test_folder", return_value=True):
        assert roots.test_folders(ports, the_team, "/tree", "owner", "unit", []) == ["kit", "unrelated"]


@pytest.mark.parametrize(
    "root, files, env, group, explicit_roots, expected",
    [
        pytest.param("tests/runtime/tests/unit", ["tests/runtime/tests/unit/test_x.py"],
                     {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", None, [], id="unit-only-root"),
        pytest.param("kit", ["kit/pyproject.toml", "kit/tests/unit/test_a.py", "kit/tests/integration/test_b.py"],
                     {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", None, ["tests z (kit)"], id="mixed-root"),
        pytest.param("lib/dan/tests", ["lib/dan/tests/test_wuji.py"], {"CODETEAM_KINDS_BY_NAME": "1"},
                     "integration", None, [], id="shared-lib-tests"),
        pytest.param("lib/dan/tests", ["lib/dan/tests/test_wuji.py"], {}, "integration", None,
                     ["tests z (lib/dan/tests)"], id="shared-lib-tests-kinds-off"),
        pytest.param("zone/tests/hook_cases", ["zone/tests/hook_cases/case.json"], {}, "integration", None,
                     [], id="json-only"),
        pytest.param("crate", ["crate/Cargo.toml"], {}, "integration", None,
                     ["tests z (crate)"], id="cargo-root-kept"),
        pytest.param("kit", ["kit/pyproject.toml", "kit/tests/integration/land_x.py"],
                     {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", None,
                     ["tests z (kit)"], id="script-in-kind-folder"),
        pytest.param("tests/runtime/tests/unit", ["tests/runtime/tests/unit/test_x.py"],
                     {"CODETEAM_KINDS_BY_NAME": "1"}, "unit", None,
                     ["tests z (tests/runtime/tests/unit)"], id="unit-group-unchanged"),
        pytest.param("tests/runtime/tests/unit", ["tests/runtime/tests/unit/test_x.py", "crate/Cargo.toml"],
                     {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", ["tests/runtime/tests/unit", "crate"],
                     ["tests z (crate)"], id="explicit-roots"),
    ],
)
def test_zone_tests_group_roots(root, files, env, group, explicit_roots, expected):
    ports = memory()
    tree = Path("/tree")
    write_files(ports, *files)
    team = SimpleNamespace(m={"lanes": [{"name": "z", "path": "."}], "env": env},
                           zones={"z": [root]}, c=lambda key, default: default)
    steps = zone_tests(ports, team, tree, "z", "post", group=group, files=(), roots=explicit_roots)
    assert [name for name, _ in steps] == expected
    if root == "kit" and "kit/tests/unit/test_a.py" in files:
        assert "DIR=kit" in steps[0][1].split()


def test_zone_tests_roots_in_order_without_consulting_test_folders(monkeypatch):
    ports = memory()
    write_files(ports, "crates/z/Cargo.toml", "crates/a/Cargo.toml")
    team = SimpleNamespace(m={"lanes": []}, c=lambda key, default: "run {dir} zone={zone} class={cls}")
    folders = Mock(side_effect=AssertionError("test_folders must not be consulted"))
    monkeypatch.setattr(checks, "test_folders", folders)
    assert checks.zone_tests(
        ports, team, Path("/tree"), "orc", "post", group="integration", roots=["crates/z", "crates/a"]
    ) == [
        ("tests orc (crates/z)", "run crates/z zone=orc class=post"),
        ("tests orc (crates/a)", "run crates/a zone=orc class=post"),
    ]
    folders.assert_not_called()


def test_zone_tests_none_roots_retains_test_folders(monkeypatch):
    ports = memory()
    team = SimpleNamespace(m={"lanes": []}, c=lambda key, default: "run {dir} {zone} {cls}")
    folders = Mock(return_value=["crates/land"])
    monkeypatch.setattr(checks, "test_folders", folders)
    assert checks.zone_tests(ports, team, Path("/tree"), "land", "post", group="integration", roots=None, base="B") == [
        ("tests land (crates/land)", "run crates/land land post ZONE_TEST_ONE_NO_FANOUT=1")
    ]
    folders.assert_called_once_with(ports, team, Path("/tree"), "land", "integration", (), base="B")


def test_zone_tests_lane_command_wins_over_roots(monkeypatch):
    ports = memory()
    team = SimpleNamespace(
        m={"lanes": [{"name": "land", "test": "run own tests"}]}, c=lambda key, default=None: default
    )
    ports.here = Path("/tools")
    monkeypatch.setattr(checks, "lane_test_key", Mock(return_value="lane-key"))
    folders = Mock(side_effect=AssertionError("test_folders must not be consulted"))
    monkeypatch.setattr(checks, "test_folders", folders)
    assert checks.zone_tests(
        ports, team, Path("/tree"), "land", "post", group="integration", roots=["crates/other"]
    ) == [
        (
            "tests land (its lane's test)",
            "/tools/zone-tool job submit --class post --wait 0 --key lane-key -- sh -c 'run own tests'",
        )
    ]
    folders.assert_not_called()


def test_owned_folders_select_outer_packages_and_honor_unit_skips():
    ports = memory()
    tree = Path("/tree")
    team = TeamStub(tree, [{"name": "tooling", "path": "."}], {"tooling": ["tools", "scripts"]},
                    {"skip_tests": ["tools/guardian"]})
    for file in ["tools/packager/Package.swift", "tools/packager/Plugins/gen/Package.swift",
                 "tools/guardian/Cargo.toml", "scripts/helper/tests/test_x.py", "scripts/setup/pyproject.toml"]:
        ports.files.ensure_folder((tree / file).parent)
        ports.files.write_text(tree / file, "")
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=lambda tree, folder, depth: [folder])
    files = ["tools/packager/Plugins/gen/x.swift", "tools/packager/foo", "tools/guardian/src/lib.rs",
             "scripts/helper/tests/test_x.py", "scripts/setup/run.py", "scripts/plain.sh"]
    for folder in (".", "tools/*"):
        assert roots.changed_roots(ports, tree, folder, files) == []
    assert roots.test_folders(ports, team, tree, "tooling", "unit", files) == ["tools/packager", "scripts/setup"]
    assert roots.test_folders(ports, team, tree, "tooling", "integration", files) == [
        "tools/packager", "tools/guardian"]
    assert roots.test_folders(ports, team, tree, "tooling", "unit", ["scripts/plain.sh"]) == []


@pytest.mark.parametrize("group", ["unit", "integration"])
@pytest.mark.parametrize("kinds", ["1", "0"], ids=["kinds-on", "kinds-off"])
def test_test_folders_excludes_loop_fixture_directory(group, kinds):
    ports = memory()
    tree = Path("/tree")
    owns = ["v2/tests/loop_support.py", "v2/tests/fixtures/codex", "lib/dan/scheduler",
            "lib/dan/testing/scheduler*.py", "v2/[!ct]*", "v2/codeteam2/[!d]*", "v2/tests/conftest.py",
            "v2/tests/integration/test_scheduler_*", "v2/tests/integration/test_team_*",
            "v2/tests/test_check_agents_resume.py"]
    team = TeamStub(tree, [{"name": "loop", "path": ".", "owns": owns}], {"loop": owns}, {},
                    {"CODETEAM_KINDS_BY_NAME": kinds})
    write_files(ports, "v2/tests/fixtures/codex/sample.json", "lib/dan/scheduler/wake.py",
                "v2/tests/integration/test_scheduler_wake.py", "v2/tests/test_check_agents_resume.py")

    assert roots.test_folders(ports, team, tree, "loop", group) == []


def test_whole_tree_lane_uses_only_requested_command():
    ports = memory()
    lanes = [dict(name=name, path=".", test=f"run {name}") for name in ("data", "training", "testing")]
    team = TeamStub(ports.here, lanes, {lane["name"]: ["."] for lane in lanes}, {})
    step, = zone_tests(ports, team, ports.here, "data", "post", group="integration")
    assert step[0] == "tests data (its lane's test)"
    assert step[1].endswith(" -- sh -c 'run data'")
