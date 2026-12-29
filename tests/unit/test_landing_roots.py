# codechi:test zit
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from unittest.mock import ANY

import pytest

from dan.landing.landing import checks, roots
from dan.landing.landing.checks import zone_tests
from dan.landing.reach.dependencies import reach
from landing_cases import assert_slot_command, memory, scope_team


def _memory():
    ports = memory()
    ports.git_index.init("/repo")
    ports.git_index.init("/tree")
    return ports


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
    ports.files.ensure_folder((REPO / "tests"))
    ports.files.write_text(REPO / "tests/test_a.py", "")
    team = TeamStub(
        REPO,
        [{"name": "whole", "path": "."}, {"name": "aria-mcp-server", "path": "A"}],
        {"whole": ["."], "aria-mcp-server": ["A"]},
        {"check": "", "gates": ""},
    )
    assert zone_tests(ports, team, str(REPO), "whole", "full") == []


def test_skipped_owned_folder_is_not_a_landing_step():
    ports = _memory()
    REPO = ports.here.parent
    ports.files.ensure_folder((REPO / "A" / "tests" / "live"))
    ports.files.write_text(REPO / "A/tests/live/test_a.py", "")
    team = TeamStub(
        REPO,
        [{"name": "A", "path": "A", "owns": ["A/tests/live"]}],
        {"A": ["A", "A/tests/live"]},
        {"skip_tests": ["A/tests/*"], "test": "true"},
    )
    steps = zone_tests(ports, team, str(REPO), "A", "land")
    assert [n for n, _ in steps] == ["tests A (A)"]


def test_an_owned_folder_with_no_package_is_a_wall_not_a_test_root():
    ports = _memory()
    tree = ports.here.parent
    ports.files.ensure_folder((tree / "apps" / "moot-mgr"))
    ports.files.write_text(tree / "apps/moot-mgr/test_app.py", "")
    ports.files.ensure_folder((tree / "docs" / "specs" / "moot-mgr"))
    ports.files.write_text(tree / "docs/specs/moot-mgr/test_doc.py", "")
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
        ports.files.write_text(path, "")


def reach_ports():
    ports = _memory()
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
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: scopes[root], root_plan=ports.zone_tool().root_plan,
                         real_rel=ports.zone_tool().real_rel)
    with (
        patch.object(roots, "test_folder", return_value=True),
        patch.object(ports, "zone_tool", return_value=zt),
        patch.object(roots, "kit_crates", side_effect=lambda ports, tree, root: ["kit/rust"] if root == "kit" else []),
    ):
        for group in ("unit", "integration"):
            assert roots.test_folders(ports, the_team, "/tree", "owner", group, ["kit/rust/src/lib.rs"]) == [
                "kit/rust"
            ], group


def test_test_folders_dependency_document_reaches_no_dependent_root():
    ports = reach_ports()
    """D509 (Orc-Moot #4458): kit/AGENTS.md is kit's, not app's, though app depends on kit; kit's code still is."""
    the_team = scope_team()
    the_team.zones["owner"] = ["app"]
    write_files(ports, "app/Package.swift")
    zt = SimpleNamespace(scope_dirs=lambda tree, root, depth: ["app", "kit", "scripts"],
                         root_plan=ports.zone_tool().root_plan, real_rel=ports.zone_tool().real_rel)
    packages = {"/tree/app/Package.swift", "/tree/kit/Package.swift"}
    with (
        patch.object(roots, "test_folder", return_value=True),
        patch.object(ports, "zone_tool", return_value=zt),
        patch.object(roots, "kit_crates", return_value=[]),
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


@pytest.mark.parametrize(
    ("group", "owned", "expected"),
    [
        ("integration", ["tests/x/tests/unit", "tests/x/tests/integration"], ["tests/x/tests/integration"]),
        ("unit", ["apps/kit"], ["apps/kit"]),
        ("integration", ["apps/kit"], ["apps/kit"]),
    ],
)
def test_test_folders_respects_root_kind(group, owned, expected):
    ports = _memory()
    tree = Path("/tree")
    write_files(ports, "tests/x/tests/unit/test_a.py", "tests/x/tests/integration/test_b.py",
                "apps/kit/pyproject.toml", "apps/kit/tests/test_c.py")
    team = TeamStub(tree, [{"name": "owner", "path": "."}], {"owner": owned}, {})
    assert roots.test_folders(ports, team, tree, "owner", group) == expected


def test_test_folders_empty_files_unchanged():
    ports = reach_ports()
    the_team = scope_team()
    the_team.zones["owner"] = ["kit", "unrelated"]
    write_files(ports, "kit/tests/test_a.py", "unrelated/tests/test_b.py")
    with patch.object(roots, "test_folder", return_value=True):
        assert roots.test_folders(ports, the_team, "/tree", "owner", "unit", []) == ["kit", "unrelated"]


def test_zone_tests_roots_in_order_without_consulting_test_folders(monkeypatch):
    ports = _memory()
    write_files(ports, "crates/z/Cargo.toml", "crates/a/Cargo.toml")
    team = SimpleNamespace(m={"lanes": []}, c=lambda key, default: "run {dir} zone={zone} class={cls}")
    folders = Mock(side_effect=AssertionError("test_folders must not be consulted"))
    monkeypatch.setattr(checks, "test_folders", folders)
    steps = checks.zone_tests(
        ports, team, Path("/tree"), "orc", "post", group="integration", roots=["crates/z", "crates/a"]
    )
    assert [name for name, _ in steps] == ["tests orc (crates/z)", "tests orc (crates/a)"]
    for (_, command), folder in zip(steps, ("crates/z", "crates/a")):
        assert_slot_command(command, ports.here / "codeteam-slot", f"run {folder} zone=orc class=post", "post")
    folders.assert_not_called()


@pytest.mark.parametrize(
    ("group", "test_roots", "expected"),
    [
        (
            "integration",
            ["tests/x/tests/unit", "tests/x/tests/integration", "crates/a"],
            ["tests orc (tests/x/tests/integration)", "tests orc (crates/a)"],
        ),
    ],
)
def test_zone_tests_explicit_roots_respect_kind(group, test_roots, expected):
    ports = _memory()
    write_files(ports, "tests/x/tests/unit/test_a.py", "tests/x/tests/integration/test_b.py", "crates/a/Cargo.toml")
    team = SimpleNamespace(m={"lanes": []}, c=lambda key, default: "run {dir} zone={zone} class={cls}")
    steps = checks.zone_tests(ports, team, Path("/tree"), "orc", "post", group=group, roots=test_roots)
    assert [name for name, _ in steps] == expected


def test_zone_tests_none_roots_retains_test_folders(monkeypatch):
    ports = _memory()
    write_files(ports, "crates/land/Cargo.toml")
    team = SimpleNamespace(m={"lanes": []}, c=lambda key, default: "run {dir} {zone} {cls}")
    folders = Mock(return_value=["crates/land"])
    monkeypatch.setattr(checks, "test_folders", folders)
    (name, command), = checks.zone_tests(ports, team, Path("/tree"), "land", "post", group="integration", roots=None)
    assert name == "tests land (crates/land)"
    assert_slot_command(command, ports.here / "codeteam-slot", "run crates/land land post", "post")
    folders.assert_called_once_with(ports, team, Path("/tree"), "land", "integration", (), memo=ANY)


@pytest.mark.parametrize("lane,template,name,original", [
    pytest.param({"name": "land", "test": "run own tests"}, "unused {dir}",
                 "tests land (its lane's test)",
                 "/tools/zone-tool job submit --class post --wait 0 --key 'lane land test-group=integration' -- sh -c 'run own tests'", id="lane"),
    pytest.param({"name": "land"}, "run {dir} zone={zone} class={cls}",
                 "tests land (crates/other)", "run crates/other zone=land class=post", id="template"),
])
def test_zone_tests_lane_command_wins_over_roots(lane, template, name, original):
    ports = _memory()
    write_files(ports, "crates/other/Cargo.toml")
    team = SimpleNamespace(m={"lanes": [lane]}, c=lambda key, default=None: template)
    ports.here = Path("/tools")
    (actual_name, command), = checks.zone_tests(
        ports, team, Path("/tree"), "land", "post", group="integration", roots=["crates/other"]
    )
    assert actual_name == name
    assert_slot_command(command, ports.here / "codeteam-slot", original, "post")


def test_owned_folders_select_outer_packages_and_honor_unit_skips():
    ports = _memory()
    tree = Path("/tree")
    team = TeamStub(tree, [{"name": "tooling", "path": "."}], {"tooling": ["tools", "scripts"]},
                    {"skip_tests": ["tools/guardian"]})
    write_files(ports, "tools/packager/Package.swift", "tools/packager/Plugins/gen/Package.swift",
                "tools/guardian/Cargo.toml", "scripts/helper/tests/test_x.py", "scripts/setup/pyproject.toml",
                "scripts/setup/tests/test_a.py")
    tool = ports.zone_tool()
    ports.zone_tool = lambda: SimpleNamespace(scope_dirs=lambda tree, folder, depth: [folder], plan_legs=tool.plan_legs,
                                              root_plan=tool.root_plan, real_rel=tool.real_rel)
    files = ["tools/packager/Plugins/gen/x.swift", "tools/packager/foo", "tools/guardian/src/lib.rs",
             "scripts/helper/tests/test_x.py", "scripts/setup/run.py", "scripts/plain.sh"]
    for folder in (".", "tools/*"):
        assert roots.changed_roots(ports, tree, folder, files) == []
    assert roots.test_folders(ports, team, tree, "tooling", "unit", files) == ["tools/packager", "scripts/setup"]
    assert roots.test_folders(ports, team, tree, "tooling", "integration", files) == [
        "tools/packager", "tools/guardian", "scripts/setup"]
    assert roots.test_folders(ports, team, tree, "tooling", "unit", ["scripts/plain.sh"]) == []


def test_whole_tree_lane_uses_only_requested_command():
    ports = memory()
    lanes = [dict(name=name, path=".", test=f"run {name}") for name in ("data", "training", "testing")]
    team = TeamStub(ports.here, lanes, {lane["name"]: ["."] for lane in lanes}, {})
    step, = zone_tests(ports, team, ports.here, "data", "post", group="integration")
    assert step[0] == "tests data (its lane's test)"
    assert_slot_command(
        step[1], ports.here / "codeteam-slot",
        "/repo/bin/zone-tool job submit --class post --wait 0 --key 'lane data test-group=integration' -- sh -c 'run data'",
        "post",
    )
    assert "run training" not in step[1]
    assert "run testing" not in step[1]
