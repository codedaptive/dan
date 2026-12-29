# codechi:test zut
import pytest

from dan.hooks.patch_paths import patch_paths


@pytest.mark.parametrize("patch,expected", [
    pytest.param("*** Begin Patch\n*** Add File: a.txt\n+new\n*** End Patch", ["a.txt"], id="add"),
    pytest.param("*** Begin Patch\n*** Update File: old.txt\n*** Move to: new.txt\n@@\n-old\n+new\n*** End Patch", ["old.txt", "new.txt"], id="move"),
    pytest.param("*** Begin Patch\n*** Delete File: gone.txt\n*** End Patch", ["gone.txt"], id="delete"),
    pytest.param("*** Begin Patch\n*** Add File: a\n+x\n*** Update File: b\n@@\n-x\n+y\n*** Delete File: c\n*** End Patch", ["a", "b", "c"], id="three-files"),
    pytest.param("*** Begin Patch\n*** Update File: a\n*** Move to: b\n*** Delete File: a\n*** End Patch", ["a", "b"], id="duplicate"),
    pytest.param("*** Begin Patch\n+not a header\n*** End Patch", [], id="no-headers"),
    pytest.param("  *** Add File:  a  \n\t*** Update File: b\t\n *** Delete File: c \n\t*** Move to: d \t", ["a", "b", "c", "d"], id="indented-headers"),
    pytest.param(" *** Update File: a \n\t*** Move to: b\n *** Delete File: a\n*** Add File: c", ["a", "b", "c"], id="indented-unique-order"),
    pytest.param("*** Add File:a\n *** Update File:\tb\n*** Delete File:\n *** Move to:   ", [], id="exact-prefix-and-empty"),
    pytest.param("*** Add File: a\r*** Delete File: b\n*** Update File: c *** Move to: d", ["a\r*** Delete File: b", "c *** Move to: d"], id="literal-lf-only"),
    pytest.param("  *** Add File: context \n +*** Add File: added\n -*** Delete File: removed", ["context"], id="context-and-prefixed-body"),
])
def test_patch_paths(patch, expected):
    assert patch_paths(patch) == expected
