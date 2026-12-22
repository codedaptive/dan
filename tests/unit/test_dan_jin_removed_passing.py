from pathlib import Path

import pytest

from dan.jin.removed_passing import removed_passing


RECEIPT = "validation/jin/check/0123456789abcdef.json"
TESTS = "validation/jin/check/tests-fedcba9876543210.txt"


@pytest.mark.parametrize("tree,files,present,links,is_proven,expected,called", [
    pytest.param(Path("tree"), [RECEIPT], [], [], True,
                 {"validation/jin/check/0123456789abcdef.json"}, True, id="removed-proven"),
    pytest.param("tree", [RECEIPT, TESTS, "src/x.py"], [], [], True,
                 {"validation/jin/check/0123456789abcdef.json",
                  "validation/jin/check/tests-fedcba9876543210.txt"}, True, id="receipt-and-tests-list"),
    pytest.param("tree", [RECEIPT], [], [], False, set(), True, id="removed-unproven"),
    pytest.param(Path("tree"), [RECEIPT], [RECEIPT], [], True, set(), False, id="present-receipt"),
    pytest.param(Path("tree"), [RECEIPT, TESTS], [RECEIPT], [], True,
                 {"validation/jin/check/tests-fedcba9876543210.txt"}, True, id="present-and-removed"),
    pytest.param(Path("tree"), [RECEIPT], [], [RECEIPT], True, set(), False, id="link-not-removed"),
    pytest.param(Path("tree"), ["src/x.py"], [], [], True, set(), False, id="non-receipt"),
    pytest.param(Path("tree"), [".jin/check/0123456789abcdef.json"], [], [], True,
                 set(), False, id="dot-jin"),
    pytest.param(Path("tree"), ["validation/jin/0123456789abcdef.json"], [], [], True,
                 set(), False, id="direct-child"),
    pytest.param(Path("tree"), ["validation/jin/check/deep/0123456789abcdef.json"], [], [], True,
                 set(), False, id="deep-child"),
    pytest.param(Path("tree"), ["pkg/validation/jin/check/0123456789abcdef.json"], [], [], True,
                 set(), False, id="nested-validation"),
    pytest.param(Path("tree"), ["validation/jin/check/notes.json"], [], [], True,
                 set(), False, id="notes"),
    pytest.param(Path("tree"), ["validation/jin/check/tests-notahexvalue0000.txt"], [], [], True,
                 set(), False, id="non-hex-tests"),
    pytest.param(Path("tree"), ["validation/jin/check/0123456789abcdef.txt"], [], [], True,
                 set(), False, id="bare-hex-txt"),
    pytest.param(Path("tree"), ["validation/jin/check/0123456789abcdeF.json"], [], [], True,
                 set(), False, id="uppercase-hex"),
    pytest.param(Path("tree"), ["validation/jin/check/0123456789abcde.json"], [], [], True,
                 set(), False, id="short-hex"),
])
def test_removed_passing(tree, files, present, links, is_proven, expected, called):
    present_paths = {Path(tree) / name for name in present}
    link_paths = {Path(tree) / name for name in links}
    calls = []

    assert removed_passing(tree, files, exists=lambda path: path in present_paths,
                           is_link=lambda path: path in link_paths,
                           proven=lambda value: (calls.append(value), is_proven)[1]) == expected
    assert calls == ([tree] if called else [])
