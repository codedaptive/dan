# codechi:test zit
"""Initialize each missing document from its source, preserving edits."""
import pytest
from dan.testing.zone import fake_tree
from dan.zone.cmd_init_docs import cmd_init_docs


@pytest.mark.parametrize("existing", [pytest.param(None, id="fresh"), pytest.param("mine\n", id="keep-spec")])
def test_cmd_init_docs(zone_ports, tmp_path, existing):
    p = zone_ports
    zone = tmp_path / "pkg"
    docs = zone / "docs"
    spec = docs / "SPEC.md"
    interface = "## Interface: what other zones may rely on"
    sources = {"lib/dan/zone/skeleton/zone-spec.md": f"# Zone\n\n{interface}\n",
               "zone/docs/TESTING.md": "testing", "zone/docs/CHANGELOG.md": "changes",
               "zone/docs/APPLIED_ADRS.md": "decisions"}
    fake_tree(p.files, p.root, sources)
    if existing is not None:
        fake_tree(p.files, docs, {"SPEC.md": existing})
    assert cmd_init_docs([str(zone)], ports=p) == 0
    assert p.files.info(spec).is_file
    assert p.files.read_text(spec) == (existing or sources["lib/dan/zone/skeleton/zone-spec.md"])
    if existing is None:
        assert interface in p.files.read_text(spec).splitlines()
    assert not p.files.exists(docs / "INTERFACE.md")
    for name in ("TESTING.md", "CHANGELOG.md", "APPLIED_ADRS.md"):
        assert p.files.info(docs / name).is_file
        assert p.files.read_text(docs / name) == sources["zone/docs/" + name]
