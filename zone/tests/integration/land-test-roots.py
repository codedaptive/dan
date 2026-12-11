#!/opt/homebrew/bin/python3 -u
"""Stage 2's test roots below a plain owned folder (production D460, Q-tooling-roots (c), creator for Bob #4276):
which roots a landing's changed files select, and the unit steps and evidence keys they take. Each case builds its
tree of folders and package files in a temp folder and runs codeteam-land's test_folders (through zone_tests for G4's
no-files case) with zone-tool's real scope_dirs, so the group is integration (rule 11). Moved here from
production's tests/unit/land-removal-units.py at merge 18."""
import importlib
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

setup = importlib.import_module("land-v55-setup")

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

cl = setup.load_entry("cl_test_roots", run=None)

# These fixtures represent teams that have already moved over.
cl.v54_unmoved = Mock(return_value=False)


def tooling_tree(tmp: str) -> tuple[Path, SimpleNamespace]:
    """moot's tooling lane: path ".", owning plain folders that hold independent packages (Swift, Python), a folder
    that holds only a tests folder (scripts/repo_sync, no package), and a top-level file."""
    tree = Path(tmp)
    for folder in ("tools/packager/Sources", "tools/guardian/tests", "scripts/dependency_lines/tests",
                   "scripts/repo_sync/tests", "scripts/bin"):
        (tree / folder).mkdir(parents=True)
    for package in ("tools/packager/Package.swift", "tools/guardian/Package.swift",
                    "scripts/dependency_lines/pyproject.toml"):
        (tree / package).write_text("")
    team = SimpleNamespace(m={"lanes": [{"name": "tooling", "path": ".", "owns": ["tools", "scripts", "Makefile"]}]},
                           zones={"tooling": ["tools", "scripts", "Makefile"]},
                           c=lambda key, default: ["tools/guardian"] if key == "skip_tests" else default)
    return tree, team


def test_a_plain_owned_folder_runs_the_test_roots_holding_a_changed_file() -> None:
    # Creator for Bob, #4276, Q-tooling-roots (c): moot tooling's packages ran at no landing stage.
    with tempfile.TemporaryDirectory(prefix="land-roots-") as tmp:
        tree, team = tooling_tree(tmp)
        files = ["tools/packager/Sources/a.swift", "tools/packager/Package.swift",
                 "scripts/dependency_lines/tests/test_d.py", "scripts/bin/run.sh", "scripts/top.sh", "Makefile",
                 "docs/x.md"]
        assert cl.test_folders(team, tree, "tooling", "integration", files) == ["tools/packager",
                                                                                "scripts/dependency_lines"]
        assert cl.zone_tests(team, tree, "tooling", "land", group="integration", files=files) == [
            ("tests tooling (tools/packager)", "make --no-print-directory zone-test-one DIR=tools/packager CLASS=land"),
            ("tests tooling (scripts/dependency_lines)",
             "make --no-print-directory zone-test-one DIR=scripts/dependency_lines CLASS=land")]


def test_a_folder_holding_only_a_tests_folder_below_a_plain_owned_folder_is_no_root() -> None:
    # Orc-Moot #4528, D527: moot's test command runs packages only, so DIR=scripts/repo_sync exits 2 and Stage 2 asked
    # the lead for a unit record no command could make. Below a plain owned folder a root is a package or a crate.
    with tempfile.TemporaryDirectory(prefix="land-roots-") as tmp:
        tree, team = tooling_tree(tmp)
        files = ["scripts/repo_sync/mapped_blob.py", "scripts/repo_sync/tests/test_zone_command_mapping.py"]
        assert cl.changed_roots(tree, "scripts", files) == []
        assert cl.test_folders(team, tree, "tooling", "unit", files) == []
        assert cl.test_folders(team, tree, "tooling", "integration", files) == []
        with patch.object(cl, "team_env", return_value={}), patch.object(cl.subprocess, "run") as make:
            assert cl.unit_step_keys(team, tree, "tooling", files) == []
        make.assert_not_called()


def test_a_landing_that_changes_no_test_root_runs_none_and_skips_stand() -> None:
    with tempfile.TemporaryDirectory(prefix="land-roots-") as tmp:
        tree, team = tooling_tree(tmp)
        assert cl.test_folders(team, tree, "tooling", "integration") == []
        assert cl.test_folders(team, tree, "tooling", "integration", ["scripts/top.sh", "Makefile"]) == []
        changed = ["tools/guardian/tests/test_g.py"]
        assert cl.test_folders(team, tree, "tooling", "integration", changed) == ["tools/guardian"]
        assert cl.test_folders(team, tree, "tooling", "unit", changed) == []       # skip_tests, as for any root


def test_a_whole_repo_path_or_a_folder_already_a_root_adds_nothing() -> None:
    with tempfile.TemporaryDirectory(prefix="land-roots-") as tmp:
        tree, team = tooling_tree(tmp)
        assert cl.changed_roots(tree, ".", ["tools/packager/Package.swift"]) == []
        assert cl.changed_roots(tree, "tools/*", ["tools/packager/Package.swift"]) == []
        (tree / "tools" / "packager" / "Plugins" / "gen").mkdir(parents=True)
        (tree / "tools" / "packager" / "Plugins" / "gen" / "Package.swift").write_text("")
        team.zones["tooling"] = ["tools/packager"]       # a root already: it runs whole, a root inside it is not added
        assert cl.test_folders(team, tree, "tooling", "integration", ["tools/packager/Plugins/gen/x.swift"]) == [
            "tools/packager"]


def test_unit_steps_and_their_evidence_keys_take_the_changed_roots() -> None:
    with tempfile.TemporaryDirectory(prefix="land-roots-") as tmp:
        tree, team = tooling_tree(tmp)
        rec = {"tree": tree, "zone": "tooling"}
        with patch.object(cl, "stage2_steps", return_value=True) as steps:
            cl.test_units(team, rec, files=["tools/packager/Sources/a.swift"])
        assert [name for name, _ in steps.call_args.args[2]] == ["tests tooling (tools/packager)"]
        with patch.object(cl, "team_env", return_value={}), patch.object(cl.subprocess, "run", return_value=
                SimpleNamespace(returncode=0, stdout="CODETEAM-UNIT-KEY=k tools/packager\n")) as make:
            assert cl.unit_step_keys(team, tree, "tooling", ["tools/packager/Sources/a.swift"]) == ["k tools/packager"]
        assert make.call_args.args[0][-2] == "DIR=tools/packager"


SIBLING_ROOT_CASES = [
    ("all-changed", ["kit/Sources/Kit/a.swift", "kit/rust/src/lib.rs", "kit/rust-providers/src/lib.rs"],
     ["kit", "kit/rust", "kit/rust-providers"]),
    ("provider-changed", ["kit/rust-providers/src/lib.rs"], ["kit/rust-providers"]),
    ("g4-no-files", None, [
        ("tests kits (kit)", "make --no-print-directory zone-test-one DIR=kit CLASS=land"),
        ("tests kits (kit/rust)", "make --no-print-directory zone-test-one DIR=kit/rust CLASS=land"),
        ("tests kits (kit/rust-providers)", "make --no-print-directory zone-test-one DIR=kit/rust-providers CLASS=land"),
    ]),
]


def test_a_kit_runs_each_reached_sibling_crate(name, files, expected) -> None:
    with tempfile.TemporaryDirectory(prefix="land-roots-") as tmp:
        tree = Path(tmp)
        for path in ("kit/Package.swift", "kit/Sources/Kit/a.swift", "kit/rust/Cargo.toml", "kit/rust/src/lib.rs",
                     "kit/rust-providers/Cargo.toml", "kit/rust-providers/src/lib.rs"):
            file = tree / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("")
        team = SimpleNamespace(m={"lanes": [{"name": "kits", "path": "kit", "owns": ["kit"]}]},
                               zones={"kits": ["kit"]}, c=lambda key, default: default)
        actual = (cl.zone_tests(team, tree, "kits", "land", group="integration") if files is None
                  else cl.test_folders(team, tree, "kits", "integration", files))
        assert actual == expected, f"{actual!r} != {expected!r}"


if __name__ == "__main__":
    failed = 0
    for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
        if len(sys.argv) > 1 and test.__name__ not in sys.argv[1:]:
            continue
        cases = SIBLING_ROOT_CASES if test is test_a_kit_runs_each_reached_sibling_crate else [()]
        for case in cases:
            label = f"{test.__name__}[{case[0]}]" if case else test.__name__
            try:
                test(*case)
                print(f"  PASS {label}")
            except Exception as exc:
                print(f"  FAIL {label}: {type(exc).__name__}: {exc}")
                failed += 1
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
