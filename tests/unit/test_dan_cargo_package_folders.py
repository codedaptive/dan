# codechi:test zut
from pathlib import Path

import pytest

from dan.tests.support import cargo_manifest_ports
from dan.zone.workspace import cargo_package_folders


@pytest.mark.parametrize("manifests,expected", [
    pytest.param(
        {
            ".": '[workspace]\nmembers = ["crates/*"]\n',
            "crates/rules": '[package]\nname = "rules"\n',
            "crates/rules/baseline/house/1/cases/tm-house-no-expect-rust/failing": '[package]\nname = "case"\n',
            "crates/rules/baseline/house/1/cases/tm-house-no-expect-rust/passing": '[package]\nname = "case"\n',
            "crates/rules/baseline/standard/2/cases/tm-rust-dbg/failing": '[package]\nname = "case"\n',
            "crates/rules/baseline/standard/2/cases/tm-rust-dbg/passing": '[package]\nname = "case"\n',
        },
        {
            "rules": "crates/rules",
            "case": (
                "crates/rules/baseline/house/1/cases/tm-house-no-expect-rust/failing",
                "crates/rules/baseline/house/1/cases/tm-house-no-expect-rust/passing",
                "crates/rules/baseline/standard/2/cases/tm-rust-dbg/failing",
                "crates/rules/baseline/standard/2/cases/tm-rust-dbg/passing",
            ),
        },
        id="tao-case-fixtures",
    ),
    pytest.param(
        {
            ".": '[workspace]\nmembers = ["crates/*"]\n',
            "crates/a": '[package]\nname = "same"\n',
            "crates/b": '[package]\nname = "same"\n',
            "crates/c": '[package]\nname = "other"\n',
        },
        {"same": ("crates/a", "crates/b"), "other": "crates/c"},
        id="two-same-name",
    ),
    pytest.param(
        {
            ".": '[workspace]\nmembers = ["crates/*"]\n',
            "crates/a": '[package]\nname = "a"\n',
            "crates/b": '[package]\nname = "bee"\n',
        },
        {"a": "crates/a", "bee": "crates/b"},
        id="unique-names",
    ),
    pytest.param(
        {".": '[package]\nname = "root"\n'},
        {"root": "."},
        id="root-package",
    ),
])
def test_cargo_package_folders(manifests, expected):
    workspace = Path("/workspace")
    walk, is_file, read = cargo_manifest_ports(workspace, manifests)
    assert cargo_package_folders(workspace, walk=walk, is_file=is_file, read=read) == expected
