"""A zone folder gets the manifest's root links beside it, through ensure_zone_folder with folder creation faked."""
import importlib
import os

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)
cl = setup.load_entry("cl_v55_folder_root_links_zit")
real_root_links = cl.root_links
folders = setup.tm_folders(cl)


def test_zone_folder_root_links(folders, tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "root_links", real_root_links)
    folders.team.m = {"base": "main", "root_links": {"moot-pin": "{root}/moot/current"}}
    cl.ensure_zone_folder(folders.team, "app", folders.cfg)
    link = tmp_path / "zwt" / "moot-pin"
    assert link.is_symlink()
    assert os.readlink(link) == f"{tmp_path}/moot/current"
