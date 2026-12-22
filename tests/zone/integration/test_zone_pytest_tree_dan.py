# codechi:test zit
import os
import subprocess
import sys

import pytest


@pytest.mark.parametrize("case", ["tree", "beside", "unrelated"])
def test_zone_pytest_imports_dan_from_tree(root, tmp_path, case):
    scratch = tmp_path / case
    scratch.mkdir()
    if case == "tree":
        (scratch / "lib/dan/program").mkdir(parents=True)
        (scratch / "lib/dan/__init__.py").write_text("TREE_MARKER_ZPT = 1\n")
        (scratch / "lib/dan/program/__init__.py").write_text("")
        (scratch / "lib/dan/program/kinds.py").write_text("TREE_MARKER_ZPT = 1\n")
        expected = str((scratch / "lib").resolve())
        body = (
            "import os\nimport dan\nfrom dan.program import kinds\n\n"
            "def test_import():\n"
            f"    expected = {expected!r}\n"
            "    assert os.path.realpath(dan.__file__).startswith(os.path.realpath(expected) + os.sep)\n"
            "    assert hasattr(kinds, 'TREE_MARKER_ZPT')\n"
        )
    elif case == "unrelated":
        (scratch / "lib/dan").mkdir(parents=True)
        (scratch / "lib/dan/__init__.py").write_text("")
    if case != "tree":
        expected = str((root / "lib/dan/__init__.py").resolve())
        body = (
            "import os\nimport dan\n\n"
            "def test_import():\n"
            f"    expected = {expected!r}\n"
            "    assert os.path.realpath(dan.__file__) == os.path.realpath(expected)\n"
        )
    inner = scratch / "test_import.py"
    inner.write_text(body)
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, str(root / "bin/zone-pytest"), "-q", "-p", "no:cacheprovider", str(inner)],
        cwd=scratch, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
