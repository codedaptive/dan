# codechi:test zit
"""Live lane ownership and the launch fallback."""
import json

from dan.hooks.zone_guard.ownership import lane_own_owns


def test_lane_own_owns_home(tmp_path, shared_files):
    shared_files.ensure_folder((tmp_path / "t"))
    shared_files.write((tmp_path / "t" / "team.json"), json.dumps({"lanes": {"AKit": {"owns": ["packages/New"]}}}))
    assert lane_own_owns(shared_files.read_text, shared_files.expanduser("~/t/team.json"), "AKit", ["fallback"]) == ("packages/New",)


FALLBACK = [" /packages/libs/Old/ ", " / ", "", " docs/extra/ "]


def test_lane_own_owns(tmp_path, shared_files):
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
        case_path = tmp_path / f"{case}.json"
        if kind == "json":
            shared_files.write(case_path, json.dumps(content))
        elif kind == "directory":
            shared_files.ensure_folder(case_path)
        elif kind == "text":
            shared_files.write(case_path, content)
        elif kind == "bytes":
            shared_files.write(case_path, content)
        assert lane_own_owns(shared_files.read_text, None if kind == "none" else case_path, "AKit", default) == expected, case
