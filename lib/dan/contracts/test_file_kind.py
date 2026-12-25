# codechi:test zit
import stat

import pytest

from dan.ports.files import Files, is_file


@pytest.mark.parametrize("kind,linked,expected,entry_type", [
    pytest.param("regular", False, True, stat.S_IFREG, id="regular"),
    pytest.param("regular", True, True, stat.S_IFLNK, id="link-to-regular"),
    pytest.param("fifo", False, False, stat.S_IFIFO, id="fifo"),
    pytest.param("socket", False, False, stat.S_IFSOCK, id="socket"),
    pytest.param("fifo", True, False, stat.S_IFLNK, id="link-to-fifo"),
])
def test_regular_file_kind(files: Files, record_folder, make_link, make_special, kind, linked, expected, entry_type):
    target = record_folder / "target"
    if kind == "regular":
        files.write_text(target, "data")
    else:
        make_special(target, kind)
    path = record_folder / "link" if linked else target
    if linked:
        make_link(path, target)
    assert files.exists(path)
    assert not files.info(path).is_dir
    assert is_file(files, path) is expected
    assert stat.S_IFMT(files.link_mode(path)) == entry_type
