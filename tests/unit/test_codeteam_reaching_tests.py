# codechi:test zit
"""D562: unnamed changed test files do not force the whole integration folder."""
from dan.testing.landing_folders import folder_case
from dan.model.process import Result

import pytest

from dan.integration.reach import reaching_tests


@pytest.fixture
def repo(tmp_path):
    files = {
        "tests/integration/named.py": "open('lib/target.py')\n",
        "tests/integration/unnamed.py": "print('independent')\n",
        "tests/integration/conftest.py": "# configuration\n",
        "tests/integration/helpers/helper.py": "# helper\n",
        "tests/runtime/test_x.py": "pass\n",
        "lib/target.py": "pass\n",
        "data/unreferenced.bin": "data\n",
    }
    ports = folder_case(tmp_path)
    for path, text in files.items():
        target = tmp_path / path
        ports.files.ensure_folder(target.parent)
        ports.files.write_text(target, text)
    ports.proc.programs["git"] = lambda call: (0, Result(0, "\0".join(files).encode()))
    return tmp_path, ports


@pytest.mark.parametrize("changed, expected", [
    (["tests/runtime/test_x.py"], ["tests/integration/unnamed.py"]),
    (["data/unreferenced.bin"], None),
    (["tests/runtime/test_x.py", "lib/target.py"], ["tests/integration/named.py", "tests/integration/unnamed.py"]),
    (["tests/runtime/test_x.py", "data/unreferenced.bin"], None),
    (["tests/integration/conftest.py"], None),
    (["tests/integration/helpers/helper.py"], None),
], ids=["tests-folder", "non-test", "named-library", "test-and-nontest", "conftest", "helper"])
def test_reaching_tests(repo, changed, expected):
    assert reaching_tests(repo[0], "tests/integration", changed, (".md",), ports=repo[1]) == expected


@pytest.mark.parametrize("changed, expected", [
    (["lib/target.py"], [
        "tests/integration/sub/deep_test.py",
        "tests/integration/sub/test_deep.py",
    ]),
    (["tests/integration/sub/test_deep.py"], None),
], ids=["nested-reached", "nested-changed"])
def test_reaching_tests_nested_reached(tmp_path, changed, expected):
    files = {
        "tests/integration/sub/test_deep.py": "open('lib/target.py')\n",
        "tests/integration/sub/deep_test.py": "open('lib/target.py')\n",
        "tests/integration/sub/test_other.py": "open('lib/other.py')\n",
        "tests/integration/sub/helper.py": "open('lib/target.py')\n",
        "tests/integration/sub/run.sh": "open('lib/target.py')\n",
        "tests/integration/.hidden/test_dot.py": "open('lib/target.py')\n",
        "tests/integration/__pycache__/test_cache.py": "open('lib/target.py')\n",
        "lib/target.py": "pass\n",
        "lib/other.py": "pass\n",
    }
    ports = folder_case(tmp_path)
    for path, text in files.items():
        target = tmp_path / path
        ports.files.ensure_folder(target.parent)
        ports.files.write_text(target, text)
    ports.proc.programs["git"] = lambda call: (0, Result(0, "\0".join(files).encode()))
    assert reaching_tests(tmp_path, "tests/integration", changed, (".md",), ports=ports) == expected
