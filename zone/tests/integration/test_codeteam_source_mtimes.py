# codechi:test zit
"""A clone inherits timestamps for identical source files outside build and Git trees."""
import pytest

from dan.integration.source_mtimes import source_mtimes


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
def test_source_mtimes(shared_files, tmp_path, path, source_bytes, dest_bytes, expected):
    source, dest = tmp_path / "source", tmp_path / "dest"
    shared_files.ensure_folder(source)
    for root, data, stamp in ((source, source_bytes, 1_600_000_000_123_456_789),
                              (dest, dest_bytes, 1_700_000_000_987_654_321)):
        if data is not None:
            shared_files.ensure_folder((root / path).parent)
            shared_files.write(root / path, data)
            shared_files.set_times_ns(root / path, stamp, stamp)

    source_mtimes(source, dest, files=shared_files)
    assert shared_files.info(dest / path).mtime_ns == expected
