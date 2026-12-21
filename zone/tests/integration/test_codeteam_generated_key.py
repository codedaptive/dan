# codechi:test zit
"""Tests for generated_key (the `[land] generated` table)."""
import pytest

from dan.zone.workspace import generated_key


KEY_ROWS = {
    "mapping-with-generated": (
        {"land": {"generated": {"g/*.json": ["in/a", "in/b"]}}},
        {"g/*.json": ("in/a", "in/b")},
    ),
    "mapping-without-generated": ({}, {}),
    "land-without-generated": ({"land": {"other": True}}, {}),
    "home-file": (("home-file",), {"g/*.json": ("in/a", "in/b")}),
    "missing-file": (("file", None), {}),
    "unreadable-file": (("dir",), {}),
    "bad-toml": (("file", b"[land"), {}),
    "not-utf8": (("file", b"\xff\xfe = 1"), {}),
    "none": (None, {}),
    "land-not-a-table": ({"land": 1}, {}),
    "generated-not-a-table": ({"land": {"generated": ["x"]}}, {}),
    "entry-not-a-list": (
        {"land": {"generated": {"a/*.json": ["in/a"], "b/*.json": "in/b"}}},
        {"a/*.json": ("in/a",)},
    ),
}


@pytest.mark.parametrize("manifest, expected", KEY_ROWS.values(), ids=KEY_ROWS)
def test_generated_key(manifest, expected, tmp_path, shared_files):
    if manifest == ("home-file",):
        shared_files.ensure_folder((tmp_path / "m"))
        shared_files.write((tmp_path / "m" / "team.toml"), '[land.generated]\n"g/*.json" = ["in/a", "in/b"]\n')
        manifest = "~/m/team.toml"
    elif manifest == ("dir",):
        manifest = tmp_path
    elif isinstance(manifest, tuple) and manifest[0] == "file":
        content = manifest[1]
        manifest = tmp_path / "manifest.toml"
        if content is not None:
            shared_files.write(manifest, content)
    assert generated_key(manifest, files=shared_files) == expected
