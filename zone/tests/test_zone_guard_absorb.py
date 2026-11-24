import importlib.util
import json
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[2] / "share" / "claude-hooks" / "zone_guard_absorb.py"
VALUE_OPTIONS = {"-R", "--repository", "--at-operation", "--at-op", "--color", "--config", "--config-file"}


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
    record.write_text(json.dumps({"tree": str(folder), "workspace": "request-one", "bookmark": "zone/zone"}))
    return team, folder, record


@pytest.mark.parametrize("args,refused,token", [
    (["absorb"], True, "jj absorb --into 'zone/zone..@'"),
    (["absorb", "src", "glob:*.py"], True, ""),
    *[(["absorb", "--into", revset], True, f"--into `{revset}`") for revset in [
        "zone/zone-..@", "::@", "@-", "all()", "mutable()", "@", "zone/zone..",
        "zone/other..@", "zone/zone .. @",
    ]],
    (["absorb", "--into", "zone/zone..@", "-t", "zone/zone..@"], True, "2 --into values"),
    (["absorb", "-t=", "zone/zone..@"], True, ""),
    (["--config", "x=y", "absorb", "--into", "zone/zone..@"], True, "jj absorb --into 'zone/zone..@'"),
    (["absorb", "--config-file=f", "--into", "zone/zone..@"], True, "jj absorb --into 'zone/zone..@'"),
    *[(["absorb", *options], False, "") for options in [
        ["--into", "zone/zone..@"], ["--into=zone/zone..@"],
        ["--to", "zone/zone..@"], ["--to=zone/zone..@"],
        ["-t", "zone/zone..@"], ["-t=zone/zone..@"], ["-tzone/zone..@"],
        ["-it", "zone/zone..@"], ["-itzone/zone..@"], ["-it=zone/zone..@"],
    ]],
    (["--color", "never", "absorb", "--into", "zone/zone..@"], False, ""),
    (["absorb", "--from", "@", "--into", "zone/zone..@"], False, ""),
    (["absorb", "--into", "zone/zone..@", "src", "glob:*.py"], False, ""),
    (["absorb", "--into", "zone/zone..@", "--", "--into", "unrelated"], False, ""),
    (["absorb", "-R", "{folder}", "--into", "zone/zone..@"], False, ""),
    (["--config", "--into", "absorb", "zone/zone..@"], True, ""),
    (["absorb", "-f", "--into", "zone/zone..@"], True, ""),
    (["absorb", "--from", "--into", "zone/zone..@"], True, ""),
    (["absorb", "--tool", "--into", "zone/zone..@"], True, ""),
    (["absorb", "-R", "--into", "zone/zone..@"], True, ""),
    (["absorb", "-if", "--into", "zone/zone..@"], True, ""),
    (["absorb", "--", "--into", "zone/zone..@"], True, ""),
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


@pytest.mark.parametrize("bookmark,refused", [("zone/other", False), ("zone/zone", True)])
def test_record_bookmark(absorb, case, bookmark, refused):
    team, folder, record = case
    record.write_text(json.dumps({"tree": str(folder), "workspace": "request-one", "bookmark": "zone/other"}))
    result = absorb(["absorb", "--into", bookmark + "..@"], str(folder), str(team), "zone", VALUE_OPTIONS)
    assert (result is not None) == refused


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


@pytest.mark.parametrize("relative", ["zwt/zone", "workcrews/zone/x", "wo/other/request-one", "outside"])
def test_nonrequest_folder_is_not_judged(absorb, case, tmp_path, relative):
    team, _, _ = case
    folder = tmp_path / relative if relative == "outside" else team / relative
    (folder / ".jj").mkdir(parents=True)
    assert absorb(["absorb"], str(folder), str(team), "zone", VALUE_OPTIONS) is None


@pytest.mark.parametrize("bad_record", [
    "missing", "unreadable", "invalid-json", "nested-record", "list", "no-workspace", "no-bookmark", "number-bookmark",
    "quote-bookmark", "space-bookmark", "dash-bookmark", "trailing-dash-bookmark", "dotdot-bookmark", "wrong-tree", "number-tree", "nul-tree",
])
def test_bad_record_is_refused_and_names_record(absorb, case, bad_record):
    team, folder, record = case
    data = {"tree": str(folder), "workspace": "request-one", "bookmark": "zone/zone"}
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
        elif bad_record == "number-bookmark":
            data["bookmark"] = 42
        elif bad_record == "quote-bookmark":
            data["bookmark"] = "zone/'zone"
        elif bad_record == "space-bookmark":
            data["bookmark"] = "zone/other zone"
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
        record.write_text(json.dumps(data))
    try:
        result = absorb(["absorb", "--into", "zone/zone..@"], str(folder), str(team), "zone", VALUE_OPTIONS)
    except RecursionError:
        result = None
    assert result is not None
    assert str(record) in result
