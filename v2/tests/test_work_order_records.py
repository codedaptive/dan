# codechi:test rit
"""Work-order record selection and recovery from unreadable entries."""
import json

import pytest
from dan.patrol.work_order_records import work_order_records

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
        pytest.param("dir", [("broken.json", "unreadable", "missing-target"), ("good.json", "json", GOOD)],
                     [GOOD], id="unreadable"),
    ],
)
def test_work_order_records(patrol_inputs, tmp_path, folder_kind, files, expected):
    ports = patrol_inputs(tmp_path)
    folder = tmp_path / "wo"
    if folder_kind == "file":
        ports.files.write_text(folder, "not a directory")
    elif folder_kind == "dir":
        ports.files.ensure_folder(folder)
        for name, kind, value in files:
            path = folder / name
            if kind == "unreadable":
                ports.files.ensure_folder(path)  # listed but unreadable as a record
            else:
                ports.files.write_text(path, json.dumps(value) if kind == "json" else value)
    assert work_order_records(ports.files, tmp_path) == expected
