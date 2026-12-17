# codechi:test rit
"""Check the distributed template independently of the copier."""


def test_shipped_zone_spec(root):
    source = root / "lib/dan/zone/skeleton/zone-spec.md"
    assert "## Interface: what other zones may rely on" in source.read_text().splitlines()
    for name in ("TESTING.md", "CHANGELOG.md", "APPLIED_ADRS.md"):
        assert (root / "zone/docs" / name).is_file()
