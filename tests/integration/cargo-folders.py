#!/opt/homebrew/bin/python3 -u
"""Cargo folder discovery through the shared package interface, with all original cases."""
import pytest


@pytest.mark.parametrize("manifests,expected", [
    ({".": "[workspace]\nmembers = []\n", "crates/a": '[package]\nname = "a"\n',
      "crates/b": '[package]\nname = "bee"\n', "target/debug/x": '[package]\nname = "ignored-target"\n',
      ".hidden/y": '[package]\nname = "ignored-hidden"\n',
      "node_modules/z": '[package]\nname = "ignored-node"\n'}, {"a": "crates/a", "bee": "crates/b"}),
    ({".": "[workspace]\n", "crates/a": '[package]\nname = "same"\n',
      "crates/b": '[package]\nname = "same"\n', "crates/c": '[package]\nname = "other"\n'},
     {"same": None, "other": "crates/c"}),
    ({".": '[package]\nname = "root"\n'}, {"root": "."}),
    ({"crates/a": '[package]\nname = "a"\n'}, None),
    ({".": "[workspace]\n", "crates/broken": '[package\nname = "broken"\n',
      "crates/good": '[package]\nname = "good"\n'}, {"good": "crates/good"}),
], ids=["members-and-skipped", "duplicate-names", "root-package", "no-root", "malformed"])
def test_cargo_package_folders(tmp_path, write_manifest, cargo_folders, manifests, expected):
    for folder, text in manifests.items():
        write_manifest(tmp_path, folder, text)
    assert cargo_folders(tmp_path) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
