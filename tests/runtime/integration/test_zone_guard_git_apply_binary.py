# codechi:test rit
import shlex

import pytest


@pytest.mark.parametrize("zone,refused,quoted_tab", [
    pytest.param("BKit", True, False, id="other-zone-denied"),
    pytest.param("AKit", False, False, id="own-zone-allowed"),
    pytest.param("BKit", True, True, id="quoted-tab-other-zone-denied"),
])
def test_git_apply_binary_custom_prefixes(guard, zone, refused, quoted_tab):
    decide, home, a, b = guard.decide, guard.home, guard.a, guard.b
    patch = home / "binary.patch"
    header = ('"old/blob.bin"\t"new/blob.bin"' if quoted_tab else "old/blob.bin new/blob.bin")
    patch.write_text(f"diff --git {header}\nGIT binary patch\nliteral 16\n")
    target = b if zone == "BKit" else a
    (target / "blob.bin").write_bytes(b"\x00original binary\n")
    command = f"git -C {shlex.quote(str(target))} apply {shlex.quote(str(patch))}"
    result = decide("Bash", {"command": command}, str(a))
    if refused:
        assert result is not None
        assert str(b / "blob.bin") in result
    else:
        assert result is None
