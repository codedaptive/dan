from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.landing.cargo_package import cargo_package
from dan.landing.landing.checks import zone_tests
from landing_cases import memory


def _team(tree, root, env):
    return SimpleNamespace(
        m={"lanes": [{"name": "z", "path": ".", **({"glob": "*"} if isinstance(root, list) else {})}], "env": env},
        zones={"z": [root] if isinstance(root, str) else root},
        c=lambda key, default: default,
        root=tree,
        dir=tree / "land",
        manifest=tree / "team.toml",
    )


@pytest.mark.parametrize("root,files,env,group,expected,links", [
    pytest.param("lib/dan/tests", {"lib/dan/tests/test_wuji.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", [], {}, id="case1-shared-lib-tests"),
    pytest.param("lib/dan/tests", {"lib/dan/tests/test_wuji.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "unit", ["tests z (lib/dan/tests)"], {},
                 id="case1-unit-kept"),
    pytest.param("tests/runtime/tests/unit", {"tests/runtime/tests/unit/test_x.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", [], {}, id="case2-unit-only-root"),
    pytest.param("tests/py/unit", {"Cargo.toml": "", "tests/py/unit/test_x.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", [], {}, id="workspace-root-python-unit-only"),
    pytest.param("tests/api", {"Cargo.toml": "[workspace]\nmembers = []\n", "tests/api/main.rs": ""},
                 {}, "unit", [], {}, id="virtual-workspace-nested-rust"),
    pytest.param("zone/tests/hook_cases", {"zone/tests/hook_cases/case.json": ""}, {}, "integration", [], {},
                 id="case3-json-only"),
    pytest.param("zone/tests/hook_cases", {"zone/tests/hook_cases/case.json": ""}, {}, "unit", [], {},
                 id="case3-json-only-unit"),
    pytest.param("kit", {"kit/pyproject.toml": "", "kit/tests/integration/test_y.py": ""}, {},
                 "integration", ["tests z (kit)"], {}, id="integration-files-kept"),
    pytest.param("crate", {"crate/Cargo.toml": ""}, {}, "integration", ["tests z (crate)"], {},
                 id="cargo-root-kept"),
    pytest.param("lib/dan/tests", {"lib/dan/tests/test_wuji.py": ""}, {}, "integration",
                 ["tests z (lib/dan/tests)"], {}, id="case1-kinds-off"),
    pytest.param("kit", {"kit/pyproject.toml": "", "kit/tests/integration/test_y.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "unit", [], {}, id="integration-only-root-unit"),
    pytest.param("kit", {"kit/pyproject.toml": "", "kit/tests/check.sh": "true"}, {}, "unit",
                 ["tests z (kit)"], {}, id="shell-in-own-tests-folder"),
    pytest.param("tools/x", {"tools/x/pyproject.toml": "", "tools/x/check.sh": "true"}, {}, "unit", [], {},
                 id="shell-outside-tests"),
    pytest.param("kit", {"kit/pyproject.toml": "", "kit/tests/run.sh": ""}, {}, "unit", [], {},
                 id="run-sh-only"),
    pytest.param("zone/tests/hook_cases", {"zone/tests/hook_cases/case.sh": ""}, {}, "unit", [], {},
                 id="shell-loose-in-hook-cases"),
    pytest.param("kit", {"kit/pyproject.toml": "", "kit/tests/integration/land_x.py": "def test_a():\n    assert True\n"},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", ["tests z (kit/tests/integration/land_x.py)"], {},
                 id="script-in-kind-folder"),
    pytest.param(["bin/dan"], {"lib/dan/test_u.py": "", "lib/dan/integration/test_a.py": "",
                            "lib/dan/contracts/integration/test_b.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration",
                 ["tests z (lib/dan/contracts/integration)", "tests z (lib/dan/integration)"],
                 {"bin/dan": "../lib/dan"}, id="symlink-selects-integration-legs"),
    pytest.param(["lib/dan/integration", "bin/dan"],
                 {"lib/dan/test_u.py": "", "lib/dan/integration/test_a.py": "",
                  "lib/dan/contracts/integration/test_b.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration",
                 ["tests z (lib/dan/integration)", "tests z (lib/dan/contracts/integration)"],
                 {"bin/dan": "../lib/dan"}, id="symlink-overlap-deduplicates-leg"),
    pytest.param(["ext"], {"/repo/outside/test_u.py": "", "/repo/outside/integration/test_e.py": ""},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration", ["tests z (ext/integration)"],
                 {"ext": "/repo/outside"}, id="symlink-out-of-tree-keeps-tree-path"),
    pytest.param(["kit", "shared"],
                 {"kit/pyproject.toml": "", "shared/tests/integration/land_x.py": "def test_a():\n    assert True\n"},
                 {"CODETEAM_KINDS_BY_NAME": "1"}, "integration",
                 ["tests z (shared/tests/integration/land_x.py)"],
                 {"kit/tests/integration/land_x.py": "../../../shared/tests/integration/land_x.py"},
                 id="symlinked-leg-deduplicates-with-target-root"),
])
def test_zone_tests_select_roots_with_tests_in_group(root, files, env, group, expected, links):
    ports = memory()
    tree = Path("/tree")
    ports.git_index.init(str(tree))
    for file, content in files.items():
        path = tree / file
        ports.files.ensure_folder(path.parent)
        ports.files.write_text(path, content)
    for link, target in links.items():
        ports.files.ensure_folder((tree / link).parent)
        ports.files.symlink(tree / link, target)
    if files.get("Cargo.toml") == "[workspace]\nmembers = []\n":
        assert cargo_package(tree, root, ports=ports) is None
    steps = zone_tests(ports, _team(tree, root, env), tree, "z", "post", group=group, files=())
    assert [name for name, _ in steps] == expected
