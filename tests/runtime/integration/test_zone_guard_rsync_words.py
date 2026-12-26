# codechi:test zit
import shlex

import pytest


@pytest.mark.parametrize("operation,grant,allowed", [
    pytest.param("rsync-log-file-tilde-twice", "no-grant", False, id="rsync-log-file-tilde-twice"),
    pytest.param("rsync-temp-dir-short", "no-grant", False, id="rsync-temp-dir-short"),
    pytest.param("rsync-temp-dir-glued", "no-grant", False, id="rsync-temp-dir-glued"),
    pytest.param("rsync-write-batch", "no-grant", False, id="rsync-write-batch"),
    pytest.param("rsync-only-write-batch", "no-grant", False, id="rsync-only-write-batch"),
    pytest.param("rsync-temp-dir-cluster", "no-grant", False, id="rsync-temp-dir-cluster"),
    pytest.param("rsync-temp-dir-cluster-glued", "no-grant", False, id="rsync-temp-dir-cluster-glued"),
    pytest.param("rsync-write-batch-space", "no-grant", False, id="rsync-write-batch-space"),
    pytest.param("rsync-temp-dir-inside", "no-grant", True, id="rsync-temp-dir-inside"),
    pytest.param("rsync-temp-dir-equals", "no-grant", False, id="rsync-temp-dir-equals"),
    pytest.param("rsync-temp-dir-equals-inside", "no-grant", True, id="rsync-temp-dir-equals-inside"),
    pytest.param("rsync-write-batch-sh", "no-grant", False, id="rsync-write-batch-sh"),
    pytest.param("rsync-write-batch-sh-space", "no-grant", False, id="rsync-write-batch-sh-space"),
    pytest.param("rsync-only-write-batch-sh", "no-grant", False, id="rsync-only-write-batch-sh"),
    pytest.param("rsync-only-write-batch-sh-space", "no-grant", False, id="rsync-only-write-batch-sh-space"),
    pytest.param("rsync-write-batch-sh-inside", "no-grant", True, id="rsync-write-batch-sh-inside"),
    pytest.param("rsync-temp-prefix", "no-grant", False, id="rsync-temp-prefix"),
    pytest.param("rsync-temp-prefix-space", "no-grant", False, id="rsync-temp-prefix-space"),
    pytest.param("rsync-write-batch-prefix", "no-grant", False, id="rsync-write-batch-prefix"),
    pytest.param("rsync-temp-prefix-inside", "no-grant", True, id="rsync-temp-prefix-inside"),
])
def test_decide_rsync_words(guard, operation, grant, allowed):
    cwd, other = guard.a, guard.b
    guard.allow_file.write_text('[AKit]\nwrite = []\n')
    if operation == "rsync-log-file-tilde-twice":
        (other / "~").mkdir()
        (other / "~/x").touch()
    if operation in ("rsync-write-batch-sh", "rsync-write-batch-sh-space",
                     "rsync-only-write-batch-sh", "rsync-only-write-batch-sh-space"):
        (cwd / "b.sh").symlink_to(other / "b.sh")
    guard.make_production()
    calls = {
        "rsync-log-file-tilde-twice": (f"rsync --log-file=~/x ~/x {shlex.quote(str(cwd / 'dest'))}", other),
        "rsync-temp-dir-short": (f"rsync -T {shlex.quote(str(other))} a b", cwd),
        "rsync-temp-dir-glued": (f"rsync -T{shlex.quote(str(other))} a b", cwd),
        "rsync-write-batch": (f"rsync --write-batch={shlex.quote(str(other / 'b'))} a b", cwd),
        "rsync-only-write-batch": (f"rsync --only-write-batch={shlex.quote(str(other / 'b'))} a b", cwd),
        "rsync-temp-dir-cluster": (f"rsync -avT {shlex.quote(str(other))} a b", cwd),
        "rsync-temp-dir-cluster-glued": (f"rsync -avT{shlex.quote(str(other))} a b", cwd),
        "rsync-write-batch-space": (f"rsync --write-batch {shlex.quote(str(other / 'b'))} a b", cwd),
        "rsync-temp-dir-inside": (f"rsync -T {shlex.quote(str(cwd))} a b", cwd),
        "rsync-temp-dir-equals": (f"rsync -T={shlex.quote(str(other))} a b", cwd),
        "rsync-temp-dir-equals-inside": (f"rsync -T={shlex.quote(str(cwd))} a b", cwd),
        "rsync-write-batch-sh": ("rsync --write-batch=b a dest", cwd),
        "rsync-write-batch-sh-space": ("rsync --write-batch b a dest", cwd),
        "rsync-only-write-batch-sh": ("rsync --only-write-batch=b a dest", cwd),
        "rsync-only-write-batch-sh-space": ("rsync --only-write-batch b a dest", cwd),
        "rsync-write-batch-sh-inside": ("rsync --write-batch=b a dest", cwd),
        "rsync-temp-prefix": (f"rsync --temp={shlex.quote(str(other))} a b", cwd),
        "rsync-temp-prefix-space": (f"rsync --temp {shlex.quote(str(other))} a b", cwd),
        "rsync-write-batch-prefix": (f"rsync --write-b={shlex.quote(str(other / 'b'))} a b", cwd),
        "rsync-temp-prefix-inside": (f"rsync --temp={shlex.quote(str(cwd))} a b", cwd),
    }
    command, call_cwd = calls[operation]
    result = guard.decide("Bash", {"command": command}, str(call_cwd))
    if allowed:
        assert result is None
    else:
        assert isinstance(result, str)
