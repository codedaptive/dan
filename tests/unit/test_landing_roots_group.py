from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.landing.checks import zone_tests
from landing_cases import memory


def _team(tree, root):
    return SimpleNamespace(
        m={"lanes": [{"name": "z", "path": "."}], "env": {}},
        zones={"z": [root]},
        c=lambda key, default: default,
        root=tree,
        dir=tree / "land",
        manifest=tree / "team.toml",
    )


@pytest.mark.parametrize("root,files,group,expected", [
    pytest.param("lib/dan/tests", ["lib/dan/tests/test_wuji.py"], "integration", [],
                 id="case1-shared-lib-tests"),
    pytest.param("lib/dan/tests", ["lib/dan/tests/test_wuji.py"], "unit",
                 ["tests z (lib/dan/tests)"], id="case1-unit-kept"),
    pytest.param("tests/runtime/tests/unit", ["tests/runtime/tests/unit/test_x.py"], "integration", [],
                 id="case2-unit-only-root"),
    pytest.param("zone/tests/hook_cases", ["zone/tests/hook_cases/case.json"], "integration", [],
                 id="case3-json-only"),
    pytest.param("zone/tests/hook_cases", ["zone/tests/hook_cases/case.json"], "unit", [],
                 id="case3-json-only-unit"),
    pytest.param("kit", ["kit/pyproject.toml", "kit/tests/integration/test_y.py"], "integration",
                 ["tests z (kit)"], id="integration-files-kept"),
    pytest.param("crate", ["crate/Cargo.toml"], "integration", ["tests z (crate)"],
                 id="cargo-root-kept"),
])
def test_zone_tests_select_roots_with_tests_in_group(root, files, group, expected):
    ports = memory()
    tree = Path("/tree")
    for file in files:
        path = tree / file
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, "")
    steps = zone_tests(ports, _team(tree, root), tree, "z", "post", group=group, files=())
    assert [name for name, _ in steps] == expected
