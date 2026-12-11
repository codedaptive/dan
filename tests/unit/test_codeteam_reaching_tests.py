"""D562: unnamed changed test files do not force the whole integration folder."""
import subprocess

import pytest

from codeteam_reaching_tests import reaching_tests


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
    for path, text in files.items():
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    return tmp_path


@pytest.mark.parametrize("changed, expected", [
    (["tests/runtime/test_x.py"], ["tests/integration/unnamed.py"]),
    (["data/unreferenced.bin"], None),
    (["tests/runtime/test_x.py", "lib/target.py"], ["tests/integration/named.py", "tests/integration/unnamed.py"]),
    (["tests/runtime/test_x.py", "data/unreferenced.bin"], None),
    (["tests/integration/conftest.py"], None),
    (["tests/integration/helpers/helper.py"], None),
], ids=["tests-folder", "non-test", "named-library", "test-and-nontest", "conftest", "helper"])
def test_reaching_tests(repo, changed, expected):
    assert reaching_tests(repo, "tests/integration", changed, (".md",)) == expected
