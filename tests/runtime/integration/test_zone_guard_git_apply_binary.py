import shlex

import pytest


@pytest.mark.parametrize("zone,refused,quoted_tab", [
    pytest.param("BKit", True, False, id="other-zone-denied"),
    pytest.param("AKit", False, False, id="own-zone-allowed"),
    pytest.param("BKit", True, True, id="quoted-tab-other-zone-denied"),
])
def test_git_apply_binary_custom_prefixes(guard, pinned_git, zone, refused, quoted_tab):
    decide, home, a, b = guard.decide, guard.home, guard.a, guard.b
    repo = home / "patch-repo"
    repo.mkdir()
    pinned_git(repo, "init")
    (repo / "blob.bin").write_bytes(b"\x00original binary\n")
    pinned_git(repo, "add", "blob.bin")
    pinned_git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "base")
    (repo / "blob.bin").write_bytes(b"\x00changed binary\n")
    patch = home / "binary.patch"
    patch.write_bytes(pinned_git(repo, "diff", "--binary", "--src-prefix=old/", "--dst-prefix=new/"))
    lines = patch.read_bytes().splitlines()
    assert lines[0].startswith(b"diff --git old/")
    assert b"GIT binary patch" in lines
    assert not any(line.startswith((b"--- ", b"+++ ")) for line in lines)
    if quoted_tab:
        assert lines[0] == b"diff --git old/blob.bin new/blob.bin"
        patch.write_bytes(patch.read_bytes().replace(
            b"diff --git old/blob.bin new/blob.bin\n",
            b'diff --git "old/blob.bin"\t"new/blob.bin"\n', 1,
        ))

    target = b if zone == "BKit" else a
    (target / "blob.bin").write_bytes(b"\x00original binary\n")
    pinned_git(home, "-C", str(target), "apply", "--check", str(patch))
    command = f"git -C {shlex.quote(str(target))} apply {shlex.quote(str(patch))}"
    result = decide("Bash", {"command": command}, str(a))
    if refused:
        assert result is not None
        assert str(b / "blob.bin") in result
    else:
        assert result is None
