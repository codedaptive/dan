import os

import pytest

from codeteam_source_mtimes import source_mtimes


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize(
    "path, source_bytes, dest_bytes, expected",
    [
        pytest.param("src/lib.rs", b"same", b"same", 1_600_000_000_123_456_789, id="identical-nested"),
        pytest.param("src/lib.rs", b"same", b"diff", 1_700_000_000_987_654_321, id="changed-same-size"),
        pytest.param("src/lib.rs", None, b"only", 1_700_000_000_987_654_321, id="missing-source"),
        pytest.param("nested/.jj/x", b"same", b"same", 1_600_000_000_123_456_789, id="identical-under-jj"),
        pytest.param("nested/cargo-target/x", b"same", b"same", 1_700_000_000_987_654_321, id="skip-cargo-target"),
        pytest.param("nested/.git/x", b"same", b"same", 1_700_000_000_987_654_321, id="skip-git"),
    ],
)
def test_source_mtimes(tmp_path, path, source_bytes, dest_bytes, expected):
    source = tmp_path / "source"
    dest = tmp_path / "dest"
    source.mkdir()
    (dest / path).parent.mkdir(parents=True)
    (dest / path).write_bytes(dest_bytes)
    os.utime(dest / path, ns=(1_700_000_000_987_654_321, 1_700_000_000_987_654_321))
    if source_bytes is not None:
        (source / path).parent.mkdir(parents=True, exist_ok=True)
        (source / path).write_bytes(source_bytes)
        os.utime(source / path, ns=(1_600_000_000_123_456_789, 1_600_000_000_123_456_789))

    source_mtimes(source, dest)

    assert (dest / path).stat().st_mtime_ns == expected
