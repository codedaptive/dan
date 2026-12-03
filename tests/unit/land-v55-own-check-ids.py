import importlib
import sys

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_own_check_ids")


@pytest.mark.parametrize("path,nested,files,expected", [
    ("app", ["app/sub"], {
        "app/jin.toml": '[[check]]\nid="first"\nlevel="zone"\n[[check]]\nid="second"\nlevel="zone"\n',
        "app/sub/jin.toml": '[[check]]\nid="nested"\nlevel="zone"\n',
        "app/z/jin.toml": '[[check]]\nid="last"\nlevel="zone"\n',
    }, ["first", "second", "last"]),
    (".", ["app", "lib"], {
        "jin.toml": '[[check]]\nid="root"\nlevel="zone"\n',
        "other/jin.toml": '[[check]]\nid="other"\nlevel="zone"\n',
        "app/jin.toml": '[[check]]\nid="app"\nlevel="zone"\n',
        "lib/jin.toml": '[[check]]\nid="lib"\nlevel="zone"\n',
    }, ["root", "other"]),
    ("app", [], {"app/jin.toml":
        '[[check]]\nid="unit"\nlevel="unit"\n[[check]]\nid="zone"\nlevel="zone"\n'
        '[[check]]\nid="integration"\nlevel="integration"\n[[check]]\nid="unlevelled"\n'}, ["zone"]),
    ("app", [], {"app/bad/jin.toml": '[[check]\n'}, None),
    ("app", [], {"app/bad/jin.toml": '[[check]]\nlevel="zone"\n'}, None),
    ("app", [], {"app/bad/jin.toml": '[check]\nid="one"\nlevel="zone"\n'}, None),
], ids=["nested", "root", "level", "invalid-toml", "no-id", "single-table"])
def test_own_check_ids(tmp_path, path, nested, files, expected):
    for name, content in files.items():
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
    if expected is None:
        with pytest.raises(ValueError, match="app/bad/jin.toml"):
            cl.own_check_ids(tmp_path, path, nested, "zone")
    else:
        assert cl.own_check_ids(tmp_path, path, nested, "zone") == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
