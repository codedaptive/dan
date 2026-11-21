"""Integration tests for the work-order record reader (D590), using files under tmp_path."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.work_order_records import work_order_records  # noqa: E402
from conftest import integration_module  # noqa: E402

pytestmark = integration_module

GOOD = {"tree": "/one", "zone": "alpha", "wo": "one"}


@pytest.mark.parametrize(
    "folder_kind, files, expected",
    [
        pytest.param("missing", [], [], id="missing_folder"),
        pytest.param("file", [], [], id="path_is_file"),
        pytest.param("dir", [("z.json", "json", {"tree": "/z", "zone": "alpha", "wo": "z"}),
                             ("a.json", "json", {"tree": "/a", "zone": "beta", "wo": "a", "extra": 7})],
                     [{"tree": "/a", "zone": "beta", "wo": "a", "extra": 7},
                      {"tree": "/z", "zone": "alpha", "wo": "z"}], id="sorted"),
        *[pytest.param("dir", [(name, "json", GOOD)], [], id=f"non_open_{name}")
          for name in ("one.landed.json", "one.retired.json", "one.txt")],
        pytest.param("dir", [("bad.json", "text", "{bad json"), ("good.json", "json", GOOD)],
                     [GOOD], id="invalid_json"),
        *[pytest.param("dir", [("one.json", "json", value)], [], id=f"non_object_{i}")
          for i, value in enumerate((None, [], "string", 17))],
        *[pytest.param("dir", [("one.json", "json", {k: v for k, v in GOOD.items() if k != missing})],
                       [], id=f"missing_{missing}") for missing in ("tree", "zone", "wo")],
        *[pytest.param("dir", [("bad.json", "json", {"tree": "/bad", "zone": "alpha", "wo": "bad", field: value}),
                               ("good.json", "json", GOOD)], [GOOD], id=f"non_string_{field}_{i}")
          for i, (field, value) in enumerate((("tree", None), ("tree", 17), ("wo", None), ("wo", 17),
                                               ("zone", None), ("zone", ["alpha"])))],
        pytest.param("dir", [("broken.json", "symlink", "missing-target"), ("good.json", "json", GOOD)],
                     [GOOD], id="unreadable"),
    ],
)
def test_work_order_records(tmp_path, folder_kind, files, expected):
    folder = tmp_path / "wo"
    if folder_kind == "file":
        folder.write_text("not a directory")
    elif folder_kind == "dir":
        folder.mkdir()
        for name, kind, value in files:
            path = folder / name
            if kind == "symlink":
                path.symlink_to(folder / value)
            else:
                path.write_text(json.dumps(value) if kind == "json" else value)
    assert work_order_records(tmp_path) == expected
