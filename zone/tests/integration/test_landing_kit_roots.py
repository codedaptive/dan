# codechi:test zit
import subprocess
from types import SimpleNamespace

import pytest

from dan.landing.landing import roots
from dan.landing.queue.units import unit_folders
from dan.program.landing import landing_ports


LATTICE = "packages/libs/LatticeLib"
LATTICE_MANIFESTS = [f"{LATTICE}/Package.swift", f"{LATTICE}/rust/Cargo.toml", f"{LATTICE}/rust-providers/Cargo.toml",
                     f"{LATTICE}/swift-providers/Package.swift"]
LATTICE_ROOTS = [LATTICE, f"{LATTICE}/rust", f"{LATTICE}/rust-providers", f"{LATTICE}/swift-providers"]


def kit_tree(tmp_path, manifests, untracked=(), deleted=()):
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    for name in manifests:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
    subprocess.run(["git", "-C", str(tmp_path), "add", "--all"], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "commit", "-qm", "fixture"],
        check=True,
    )
    for name in deleted:
        (tmp_path / name).unlink()
    for name in untracked:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")


def kit_team(root, skip=()):
    return SimpleNamespace(
        m={"lanes": [{"name": "kit", "path": root}]},
        zones={"kit": [root]},
        c=lambda key, default: {"skip_tests": list(skip)}.get(key, default),
    )


@pytest.mark.parametrize(
    "root, manifests, untracked, deleted, group, skip, expected",
    [
        pytest.param(
            "kit", ["kit/Package.swift", "kit/swift-providers/Package.swift"], [], (), "integration", [],
            ["kit", "kit/swift-providers"], id="kit-swift-child",
        ),
        pytest.param(
            "kit", ["kit/pyproject.toml", "kit/python/pyproject.toml", "kit/python/tests/integration/test_a.py"],
            [], (), "integration", [],
            ["kit", "kit/python"], id="pyproject-child",
        ),
        pytest.param(
            "kit", ["kit/Package.swift", "kit/Tests/Fixtures/Package.swift"], [], (), "integration", [],
            ["kit"], id="deep-fixture-swift",
        ),
        pytest.param(
            "kit", ["kit/Package.swift", "kit/vendor/x/Cargo.toml"], [], (), "integration", [],
            ["kit"], id="deep-vendor-cargo",
        ),
        pytest.param(
            "kit", ["kit/Package.swift", "kit/rust/Cargo.toml"], [], (), "unit", ["kit/r*"],
            ["kit"], id="skip-tests-unit",
        ),
        pytest.param(
            "kit", ["kit/Package.swift", "kit/other/Package.swift", "kit/other/Cargo.toml"],
            [], (), "integration", [], ["kit", "kit/other"], id="both-manifests",
        ),
        pytest.param(
            "kit", ["kit/Package.swift"], ["kit/extra/Package.swift"], (), "integration", [],
            ["kit"], id="untracked-child",
        ),
        pytest.param(
            "kit", ["kit/Cargo.toml", "kit/rust/schema-migrations/Cargo.toml"], [], (), "integration", [],
            ["kit", "kit/rust/schema-migrations"], id="nested-crate",
        ),
        pytest.param(
            "kit", ["kit/Package.swift", "kit/rust/Cargo.toml"], [], ("kit/rust/Cargo.toml",), "integration", [],
            ["kit"], id="deleted-crate",
        ),
        pytest.param(
            "kit", ["kit/rust/Cargo.toml"], [], (), "unit", [], ["kit"], id="no-kit-manifest",
        ),
    ],
)
def test_kit_package_roots(tmp_path, root, manifests, untracked, deleted, group, skip, expected):
    kit_tree(tmp_path, manifests, untracked, deleted)
    assert roots.test_folders(landing_ports(tmp_path), kit_team(root, skip), tmp_path, "kit", group) == expected


@pytest.mark.parametrize("select", [
    pytest.param(lambda ports, team, tree: roots.test_folders(ports, team, tree, "kit", "integration"), id="zone-zit"),
    pytest.param(lambda ports, team, tree: unit_folders(team, tree, "kit", (), ports=ports), id="unit-group"),
])
def test_lattice_roots_per_landing_path(tmp_path, select):
    kit_tree(tmp_path, LATTICE_MANIFESTS)
    assert select(landing_ports(tmp_path), kit_team(LATTICE), tmp_path) == LATTICE_ROOTS
