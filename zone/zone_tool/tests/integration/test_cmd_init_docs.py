import pytest

from zone_tool.cmd_init_docs import cmd_init_docs


@pytest.mark.parametrize("existing", [
    pytest.param(None, id="fresh"),
    pytest.param("mine\n", id="keep-spec"),
])
def test_cmd_init_docs(tmp_path, existing):
    docs = tmp_path / "docs"
    spec = docs / "SPEC.md"
    if existing is not None:
        docs.mkdir()
        spec.write_text(existing)

    assert cmd_init_docs([str(tmp_path)]) == 0

    if existing is not None:
        assert spec.read_text() == existing
    else:
        assert spec.is_file()
        assert "## Interface: what other zones may rely on" in spec.read_text().splitlines()
        assert not (docs / "INTERFACE.md").exists()
        assert (docs / "TESTING.md").is_file()
        assert (docs / "CHANGELOG.md").is_file()
        assert (docs / "APPLIED_ADRS.md").is_file()
