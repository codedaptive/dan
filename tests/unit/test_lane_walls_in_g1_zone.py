# codechi:test zut
import pytest

from dan.paths.walls import Walls


@pytest.mark.parametrize("zone,owns,rel,expected", [
    pytest.param(".", ("tools",), "tools/x.py", True, id="root-owned-child"),
    pytest.param(".", ("tools",), "tools", True, id="root-owned-exact"),
    pytest.param(".", ("tools",), "toolsx/a", False, id="root-owned-prefix"),
    pytest.param(".", ("tools",), "src/x.py", False, id="root-unclaimed-other-lane"),
    pytest.param(".", (), "anything/x", True, id="root-whole-repo"),
    pytest.param("src", ("docs/a.md",), "src/x", True, id="zone-child"),
    pytest.param("src", ("docs/a.md",), "src", True, id="zone-exact"),
    pytest.param("src", ("docs/a.md",), "docs/a.md", True, id="zone-owned-file"),
    pytest.param("src", ("docs/a.md",), "lib/x", False, id="outside-zone"),
    pytest.param("src", ("docs/a.md",), "srcx/y", False, id="zone-prefix"),
    pytest.param("src", ("docs/a.md",), "SRC/x", False, id="zone-case"),
    pytest.param("src/", (), "src/x", True, id="zone-trailing-slash"),
    pytest.param("/src/", (), "src/x", True, id="zone-surrounding-slashes"),
    pytest.param("", (), "lib/x", True, id="empty-zone"),
    pytest.param(".", ("apps/*",), "apps/m/x", True, id="glob-crosses-slash"),
    pytest.param(".", ("apps/*",), "Apps/m/x", False, id="glob-case"),
    pytest.param("src", (".",), "anything/x", True, id="owned-dot"),
    pytest.param("src", ("/",), "anything/x", False, id="owned-empty"),
    pytest.param("src", (" ",), "anything/x", False, id="owned-space-only"),
    pytest.param("src", (" /docs/ ",), "docs/x", True, id="owned-spaces-trimmed"),
    pytest.param("src", ("/docs/",), "docs/x", True, id="owned-surrounding-slashes"),
],
)
def test_in_g1_zone(zone, owns, rel, expected):
    walls = Walls(lane="me", zone=zone, owns=owns,
                  lanes={"me": {"path": zone, "owns": list(owns)}, "other": {"path": "vendor"}}, zone_docs={})
    assert walls.in_g1_zone(rel) is expected
