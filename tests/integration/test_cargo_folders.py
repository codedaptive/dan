# codechi:test zit
"""Cargo folder discovery through the shared package interface, with all original cases."""

import pytest

from dan.zone.workspace import cargo_package_folders


@pytest.mark.parametrize("manifests,expected", [
    ({".": "[workspace]\nmembers = []\n", "crates/a": '[package]\nname = "a"\n',
      "crates/b": '[package]\nname = "bee"\n', "target/debug/x": '[package]\nname = "ignored-target"\n',
      ".hidden/y": '[package]\nname = "ignored-hidden"\n',
      "node_modules/z": '[package]\nname = "ignored-node"\n'}, {"a": "crates/a", "bee": "crates/b"}),
    ({".": "[workspace]\n", "crates/a": '[package]\nname = "same"\n',
      "crates/b": '[package]\nname = "same"\n', "crates/c": '[package]\nname = "other"\n'},
     {"same": ("crates/a", "crates/b"), "other": "crates/c"}),
    ({".": '[package]\nname = "root"\n'}, {"root": "."}),
    ({"crates/a": '[package]\nname = "a"\n'}, None),
    ({".": "[workspace]\n", "crates/broken": '[package\nname = "broken"\n',
      "crates/good": '[package]\nname = "good"\n'}, {"good": "crates/good"}),
], ids=["members-and-skipped", "duplicate-names", "root-package", "no-root", "malformed"])
def test_cargo_package_folders(tmp_path, shared_files, manifests, expected):
    for folder, text in manifests.items():
        shared_files.ensure_folder(tmp_path / folder)
        shared_files.write(tmp_path / folder / "Cargo.toml", text)
    assert cargo_package_folders(tmp_path, walk=shared_files.walk, read=shared_files.read_text,
                                 is_file=lambda path: shared_files.exists(path) and shared_files.info(path).is_file) == expected
