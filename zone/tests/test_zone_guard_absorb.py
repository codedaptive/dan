import importlib.util
import json
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[2] / "share" / "claude-hooks" / "zone_guard_absorb.py"
VALUE_OPTIONS = {"-R", "--repository", "--at-operation", "--at-op", "--color", "--config", "--config-file"}
ZB = "1111111111111111111111111111111111111111"
M0 = "2222222222222222222222222222222222222222"
P1 = "3333333333333333333333333333333333333333"
P2 = "4444444444444444444444444444444444444444"


@pytest.fixture
def absorb():
    spec = importlib.util.spec_from_file_location("zone_guard_absorb", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.absorb_refusal


@pytest.fixture
def case(tmp_path):
    team = tmp_path / "team"
    folder = team / "wo" / "zone" / "request-one"
    (folder / ".jj").mkdir(parents=True)
    record = team / "land" / "wo" / "request-one.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"tree": str(folder), "workspace": "request-one", "bookmark": "zone/zone", "zone_boundary": ZB}))
    return team, folder, record


@pytest.mark.parametrize("args,refused,token", [
    (["absorb"], True, "jj absorb --into '1111111111111111111111111111111111111111..@'"),
    (["absorb", "src", "glob:*.py"], True, ""),
    *[(["absorb", "--into", revset], True, f"--into `{revset}`") for revset in [
        "zone/zone-..@", "::@", "zone/zone..",
        "zone/other..@", "zone/zone .. @",
    ]],
    (["absorb", "--into", "1111111111111111111111111111111111111111..@", "-t", "1111111111111111111111111111111111111111..@"], True, "2 --into values"),
    (["absorb", "-t=", "1111111111111111111111111111111111111111..@"], True, ""),
    (["--config", "x=y", "absorb", "--into", "1111111111111111111111111111111111111111..@"], True, "jj absorb --into '1111111111111111111111111111111111111111..@'"),
    (["absorb", "--config-file=f", "--into", "1111111111111111111111111111111111111111..@"], True, "jj absorb --into '1111111111111111111111111111111111111111..@'"),
    *[(["absorb", *options], False, "") for options in [
        ["--into", "1111111111111111111111111111111111111111..@"], ["--into=1111111111111111111111111111111111111111..@"],
        ["--to", "1111111111111111111111111111111111111111..@"], ["--to=1111111111111111111111111111111111111111..@"],
        ["-t", "1111111111111111111111111111111111111111..@"], ["-t=1111111111111111111111111111111111111111..@"], ["-t1111111111111111111111111111111111111111..@"],
        ["-it", "1111111111111111111111111111111111111111..@"], ["-it1111111111111111111111111111111111111111..@"],
    ]],
    (["--color", "never", "absorb", "--into", "1111111111111111111111111111111111111111..@"], False, ""),
    (["absorb", "--from", "@", "--into", "1111111111111111111111111111111111111111..@"], False, ""),
    (["absorb", "--into", "1111111111111111111111111111111111111111..@", "src", "glob:*.py"], False, ""),
    (["absorb", "--into", "1111111111111111111111111111111111111111..@", "--", "--into", "unrelated"], False, ""),
    (["absorb", "-R", "{folder}", "--into", "1111111111111111111111111111111111111111..@"], False, ""),
    (["--config", "--into", "absorb", "1111111111111111111111111111111111111111..@"], True, ""),
    (["absorb", "-f", "--into", "1111111111111111111111111111111111111111..@"], True, ""),
    (["absorb", "--from", "--into", "1111111111111111111111111111111111111111..@"], True, ""),
    (["absorb", "--tool", "--into", "1111111111111111111111111111111111111111..@"], True, ""),
    (["absorb", "-R", "--into", "1111111111111111111111111111111111111111..@"], True, ""),
    (["absorb", "-if", "--into", "1111111111111111111111111111111111111111..@"], True, ""),
    (["absorb", "--", "--into", "1111111111111111111111111111111111111111..@"], True, ""),
    (["absorb", "--help"], False, ""),
    (["absorb", "-h"], False, ""),
    (["absorb", "-ih"], False, ""),
    (["absorb", "--", "--help"], True, ""),
])
def test_absorb_refusal(absorb, case, args, refused, token):
    team, folder, _ = case
    args = [arg.replace("{folder}", str(folder)) for arg in args]
    result = absorb(args, str(folder), str(team), "zone", VALUE_OPTIONS)
    if refused:
        assert result is not None
        if token:
            assert token in result
        if args == ["absorb"]:
            assert f"`{folder}`" in result
    else:
        assert result is None


@pytest.mark.parametrize("extra,given,refused,token", [
    ({}, "1111111111111111111111111111111111111111..@", False, ""),
    ({}, "zone/zone..@", True, "jj absorb --into '1111111111111111111111111111111111111111..@'"),
    ({"merge_parents": [M0, P1, P2]}, "(1111111111111111111111111111111111111111|3333333333333333333333333333333333333333|4444444444444444444444444444444444444444)..@", False, ""),
    ({"merge_parents": [M0, P1, P2]}, "1111111111111111111111111111111111111111..@", True, "jj absorb --into '(1111111111111111111111111111111111111111|3333333333333333333333333333333333333333|4444444444444444444444444444444444444444)..@'"),
    ({"merge_parents": [M0, P1, P2]}, "(1111111111111111111111111111111111111111|2222222222222222222222222222222222222222|3333333333333333333333333333333333333333|4444444444444444444444444444444444444444)..@", True, "jj absorb --into '(1111111111111111111111111111111111111111|3333333333333333333333333333333333333333|4444444444444444444444444444444444444444)..@'"),
    ({"merge_parents": [M0]}, "1111111111111111111111111111111111111111..@", False, ""),
])
def test_record_range(absorb, case, extra, given, refused, token):
    team, folder, record = case
    data = json.loads(record.read_text())
    data.update(extra)
    record.write_text(json.dumps(data))
    result = absorb(["absorb", "--into", given], str(folder), str(team), "zone", VALUE_OPTIONS)
    assert (result is not None) == refused
    if refused:
        assert token in result
        assert str(folder) in result


def test_subfolder_is_judged_by_request_root(absorb, case):
    team, folder, _ = case
    subfolder = folder / "src"
    subfolder.mkdir()
    result = absorb(["absorb"], str(subfolder), str(team), "zone", VALUE_OPTIONS)
    assert result is not None
    assert f"`{folder}`" in result


def test_git_only_request_is_not_judged(absorb, case):
    team, folder, _ = case
    (folder / ".jj").rmdir()
    assert absorb(["absorb"], str(folder), str(team), "zone", VALUE_OPTIONS) is None


@pytest.mark.parametrize("relative", ["wo/other/request-one", "outside"])
def test_nonrequest_folder_is_not_judged(absorb, case, tmp_path, relative):
    team, _, _ = case
    folder = tmp_path / relative if relative == "outside" else team / relative
    (folder / ".jj").mkdir(parents=True)
    assert absorb(["absorb"], str(folder), str(team), "zone", VALUE_OPTIONS) is None


@pytest.mark.parametrize("bad_record", [
    "missing", "unreadable", "invalid-json", "nested-record", "list", "no-workspace", "no-bookmark",
    "quote-bookmark", "dash-bookmark", "trailing-dash-bookmark", "dotdot-bookmark", "wrong-tree", "number-tree",
    "nul-tree", "boundary-missing", "boundary-null", "boundary-short", "boundary-uppercase",
    "parents-bad-partner", "parents-not-list", "parents-empty",
])
def test_bad_record_is_refused_and_names_record(absorb, case, bad_record):
    team, folder, record = case
    data = {"tree": str(folder), "workspace": "request-one", "bookmark": "zone/zone", "zone_boundary": ZB}
    if bad_record == "missing":
        record.unlink()
    elif bad_record == "unreadable":
        record.unlink()
        record.mkdir()
    elif bad_record == "invalid-json":
        record.write_text("{")
    elif bad_record == "nested-record":
        record.write_text("[" * 200000)
    elif bad_record == "list":
        record.write_text("[]")
    else:
        if bad_record == "no-workspace":
            del data["workspace"]
        elif bad_record == "no-bookmark":
            del data["bookmark"]
        elif bad_record == "quote-bookmark":
            data["bookmark"] = "zone/'zone"
        elif bad_record == "dash-bookmark":
            data["bookmark"] = "-zone/zone"
        elif bad_record == "trailing-dash-bookmark":
            data["bookmark"] = "zone/x-"
        elif bad_record == "dotdot-bookmark":
            data["bookmark"] = "zone/x..y"
        elif bad_record == "wrong-tree":
            data["tree"] = str(team / "elsewhere")
        elif bad_record == "number-tree":
            data["tree"] = 42
        elif bad_record == "nul-tree":
            data["tree"] = str(folder) + "\x00"
        elif bad_record == "boundary-missing":
            del data["zone_boundary"]
        elif bad_record.startswith("boundary-"):
            data["zone_boundary"] = {"boundary-null": None, "boundary-short": "abc",
                                     "boundary-uppercase": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"}[bad_record]
        elif bad_record.startswith("parents-"):
            data["merge_parents"] = {"parents-bad-partner": [M0, "abc"],
                                     "parents-not-list": M0, "parents-empty": []}[bad_record]
        record.write_text(json.dumps(data))
    result = absorb(["absorb", "--into", "1111111111111111111111111111111111111111..@"], str(folder), str(team), "zone", VALUE_OPTIONS)
    assert result is not None
    assert str(record) in result
    if bad_record.startswith("boundary-"):
        assert "zone_boundary" in result
    elif bad_record.startswith("parents-"):
        assert "merge_parents" in result
