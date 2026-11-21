#!/opt/homebrew/bin/python3 -u
"""D492: a lane's current owns and the launch-environment fallback."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "share"))
from lane_own_owns import lane_own_owns  # noqa: E402

FALLBACK = [" /packages/libs/Old/ ", " / ", "", " docs/extra/ "]


def test_lane_own_owns(path):
    fallback = ("packages/libs/Old", "docs/extra")
    rows = [
        ("normalized", "json", {"lanes": {"AKit": {"owns": [" /packages/libs/New/ ", " / ", "", 42, True]}}},
         FALLBACK, ("packages/libs/New", "42", "True")),
        ("null", "json", {"lanes": {"AKit": {"owns": None}}}, FALLBACK, ()),
        ("empty", "json", {"lanes": {"AKit": {"owns": []}}}, FALLBACK, ()),
        ("non-list", "json", {"lanes": {"AKit": {"owns": "packages/libs/New"}}}, FALLBACK, fallback),
        ("missing-owns", "json", {"lanes": {"AKit": {"path": "packages/kits/AKit"}}}, FALLBACK, fallback),
        ("missing-lane", "json", {"lanes": {"BKit": {"owns": ["other"]}}}, FALLBACK, fallback),
        ("non-object-lanes", "json", {"lanes": []}, FALLBACK, fallback),
        ("missing-lanes", "json", {}, FALLBACK, fallback),
        ("non-object-lane", "json", {"lanes": {"AKit": []}}, FALLBACK, fallback),
        ("non-object-document", "json", [], FALLBACK, fallback),
        ("missing-file", "missing", None, FALLBACK, fallback),
        ("unreadable", "directory", None, FALLBACK, fallback),
        ("invalid-json", "text", "{not json", FALLBACK, fallback),
        ("invalid-utf8", "bytes", b"\xff", FALLBACK, fallback),
        ("none-path", "none", None, FALLBACK, fallback),
        ("empty-fallback", "missing", None, [], ()),
    ]
    for case, kind, content, default, expected in rows:
        case_path = path.parent / f"{case}.json"
        if kind == "json":
            case_path.write_text(json.dumps(content), encoding="utf-8")
        elif kind == "directory":
            case_path.mkdir()
        elif kind == "text":
            case_path.write_text(content, encoding="utf-8")
        elif kind == "bytes":
            case_path.write_bytes(content)
        assert lane_own_owns(None if kind == "none" else case_path, "AKit", default) == expected, case


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            with tempfile.TemporaryDirectory() as tmp:
                try:
                    fn(Path(tmp) / "team.json")
                except AssertionError:
                    print(f"FAIL {name}")
                    raise
            print(f"PASS {name}")
    print("all passed")
