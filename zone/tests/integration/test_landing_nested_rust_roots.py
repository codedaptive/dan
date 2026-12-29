# codechi:test zit
from pathlib import Path

import pytest

from dan.landing.landing import checks, roots, roots_of_group
from dan.testing.landing_folders import memory
from dan.zone.plan import plan_tests
from test_landing_roots import TeamStub, write_files


@pytest.fixture(params=["alpha_kit", "beta-kit"], ids=["alpha_kit", "beta-kit"])
def rust_tree(request, monkeypatch):
    ports = memory()
    tree = Path("/tree")
    crate = f"crates/{request.param}"
    write_files(ports, *(f"{crate}/{name}" for name in (
        "Cargo.toml", "src/lib.rs", "tests/server/main.rs", "tests/server/handlers.rs",
        "tests/cli/main.rs", "tests/support/mod.rs", "tests/fixtures/data.json",
    )), "tools/x/tests/integration/test_a.py")
    ports.files.write_text(tree / crate / "Cargo.toml", f'[package]\nname = "{request.param}"\n')

    def planned(path, rel, owned, group="unit", kinds=False, *, rust_root=None, ports):
        if rust_root is not None and ports.files.exists(path / "main.rs"):
            return [("cargo", f"{rel}/main.rs")], []
        return plan_tests(path, rel, owned, group, kinds, rust_root=rust_root, ports=ports)

    monkeypatch.setattr(roots_of_group, "plan_tests", planned)
    team = TeamStub(tree, [{"name": "z", "path": "."}], {"z": []}, {})
    return ports, tree, crate, team


@pytest.mark.parametrize("owned, expected", [
    pytest.param(["tests/server", "tests/cli", "tests/support", "tests/fixtures"],
                 ["tests/server", "tests/cli"], id="nested-only"),
    pytest.param(["tests/server", "tests/cli", "", "tests/support", "tests/fixtures"], [""], id="owned-parent"),
    pytest.param([""], [""], id="crate-only"),
    pytest.param(["/tools/x"], ["/tools/x"], id="python-root"),
])
def test_test_folders(rust_tree, owned, expected):
    ports, tree, crate, team = rust_tree
    def path(part):
        return part.lstrip("/") if part.startswith("/") else str(Path(crate) / part)
    team.zones["z"] = [path(part) for part in owned]
    assert roots.test_folders(ports, team, tree, "z", "integration") == [path(part) for part in expected]


@pytest.mark.parametrize("owned, expected, manifest, inner", [
    pytest.param(["tests/server", "tests/cli"], ["tests/server", "tests/cli"], None, False, id="nested-only"),
    pytest.param(["tests/server", "tests/cli", ""], [""], None, False, id="explicit-parent"),
    pytest.param(["", "crates/inner/tests/server"], ["", "crates/inner/tests/server"],
                 None, True, id="nearest-crate"),
    pytest.param(["", "tests/server", "tests/cli"], [""],
                 '[package] # note\nname = "{name}"\n', False, id="trailing-comment"),
    pytest.param(["", "tests/server"], ["", "tests/server"],
                 '[package]\nversion = "0.1.0"\n', False, id="no-name"),
])
def test_zone_tests(rust_tree, owned, expected, manifest, inner):
    ports, tree, crate, team = rust_tree
    if manifest is not None:
        ports.files.write_text(tree / crate / "Cargo.toml", manifest.format(name=Path(crate).name))
    if inner:
        write_files(ports, f"{crate}/crates/inner/Cargo.toml", f"{crate}/crates/inner/tests/server/main.rs")
        ports.files.write_text(tree / crate / "crates/inner/Cargo.toml", '[package]\nname = "inner"\n')
    paths = [str(Path(crate) / part) for part in owned]
    steps = checks.zone_tests(ports, team, tree, "z", "post", group="integration", roots=paths)
    assert [name for name, _ in steps] == [f"tests z ({Path(crate) / part})" for part in expected]


def test_roots_of_group_unit(rust_tree):
    ports, tree, crate, _ = rust_tree
    paths = [str(Path(crate) / "tests" / name) for name in ("server", "cli")]
    assert roots_of_group.roots_of_group(ports, tree, paths, "unit", False) == []
