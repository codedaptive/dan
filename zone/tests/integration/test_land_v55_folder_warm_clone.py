import importlib
import os

import pytest

setup = importlib.import_module("land-v55-setup")
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)
cl = setup.load_entry("cl_warm_clone")


@pytest.mark.parametrize("same_mtime, changed_mtime", [
    pytest.param(1_600_000_000_123_456_789, 1_700_000_000_123_456_789, id="mtime-success"),
])
def test_warm_clone(tmp_path, same_mtime, changed_mtime):
    src, dest = tmp_path / "src", tmp_path / "dest"
    (src / "cargo-target").mkdir(parents=True)
    (src / "cargo-target" / "build").write_bytes(b"build")
    dest.mkdir()
    for root, mtime in ((src, 1_600_000_000_123_456_789), (dest, 1_700_000_000_123_456_789)):
        for name, contents in (("same", b"same"), ("changed", b"old" if root == src else b"new")):
            path = root / name
            path.write_bytes(contents)
            os.utime(path, ns=(mtime, mtime))

    cl.warm_clone(src, dest)

    assert (dest / "cargo-target" / "build").read_bytes() == b"build"
    assert (dest / "changed").stat().st_mtime_ns == changed_mtime
    assert (dest / "same").stat().st_mtime_ns == same_mtime
