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


def judge(absorb, team, folder, args):
    return absorb(args, str(folder), str(team), "zone", VALUE_OPTIONS)


@pytest.mark.parametrize("args", [["absorb"], ["absorb", "src", "glob:*.py"]])
def test_missing_into_is_refused(absorb, case, args):
    team, folder, _ = case
    assert judge(absorb, team, folder, args) is not None


@pytest.mark.parametrize("revset", [
    "zone/zone-..@", "::@", "@-", "all()", "mutable()", "@", "zone/zone..",
    "zone/other..@", "zone/zone .. @",
])
def test_nonexact_revset_is_refused(absorb, case, revset):
    team, folder, _ = case
    text = judge(absorb, team, folder, ["absorb", "--into", revset])
    assert text is not None
    assert f"--into `{revset}`" in text


def test_two_exact_into_values_are_refused(absorb, case):
    team, folder, _ = case
    text = judge(absorb, team, folder, ["absorb", "--into", "zone/zone..@", "-t", "zone/zone..@"])
    assert text is not None
    assert "2 --into values" in text


def test_empty_attached_t_value_does_not_take_next_word(absorb, case):
    team, folder, _ = case
    assert judge(absorb, team, folder, ["absorb", "-t=", "zone/zone..@"]) is not None


@pytest.mark.parametrize("args", [
    ["--config", "x=y", "absorb", "--into", "zone/zone..@"],
    ["absorb", "--config-file=f", "--into", "zone/zone..@"],
])
def test_config_option_is_refused_with_exact_command(absorb, case, args):
    team, folder, _ = case
    text = judge(absorb, team, folder, args)
    assert text is not None
    assert "jj absorb --into 'zone/zone..@'" in text


@pytest.mark.parametrize("options", [
    ["--into", "zone/zone..@"], ["--into=zone/zone..@"],
    ["--to", "zone/zone..@"], ["--to=zone/zone..@"],
    ["-t", "zone/zone..@"], ["-t=zone/zone..@"], ["-tzone/zone..@"],
    ["-it", "zone/zone..@"], ["-itzone/zone..@"], ["-it=zone/zone..@"],
])
def test_exact_into_forms_are_allowed(absorb, case, options):
    team, folder, _ = case
    assert judge(absorb, team, folder, ["absorb", *options]) is None


@pytest.mark.parametrize("args", [
    ["--color", "never", "absorb", "--into", "zone/zone..@"],
    ["absorb", "--from", "@", "--into", "zone/zone..@"],
    ["absorb", "--into", "zone/zone..@", "src", "glob:*.py"],
    ["absorb", "--into", "zone/zone..@", "--", "--into", "unrelated"],
])
def test_exact_into_with_other_arguments_is_allowed(absorb, case, args):
    team, folder, _ = case
    assert judge(absorb, team, folder, args) is None


def test_bookmark_is_taken_from_record_not_lane(absorb, case):
    team, folder, record = case
    record.write_text(json.dumps({"tree": str(folder), "workspace": "request-one", "bookmark": "zone/other"}))
    assert judge(absorb, team, folder, ["absorb", "--into", "zone/other..@"]) is None
    assert judge(absorb, team, folder, ["absorb", "--into", "zone/zone..@"]) is not None


def test_repository_option_with_exact_into_is_allowed(absorb, case):
    team, folder, _ = case
    assert judge(absorb, team, folder, ["absorb", "-R", str(folder), "--into", "zone/zone..@"]) is None


@pytest.mark.parametrize("args", [
    ["--config", "--into", "absorb", "zone/zone..@"],
    ["absorb", "-f", "--into", "zone/zone..@"],
    ["absorb", "--from", "--into", "zone/zone..@"],
    ["absorb", "--tool", "--into", "zone/zone..@"],
    ["absorb", "-R", "--into", "zone/zone..@"],
    ["absorb", "-if", "--into", "zone/zone..@"],
    ["absorb", "--", "--into", "zone/zone..@"],
])
def test_option_values_and_filesets_do_not_count_as_into(absorb, case, args):
    team, folder, _ = case
    assert judge(absorb, team, folder, args) is not None


def test_refusal_names_folder_and_exact_command(absorb, case):
    team, folder, _ = case
    text = judge(absorb, team, folder, ["absorb"])
    assert text is not None
    assert str(folder) in text
    assert "jj absorb --into 'zone/zone..@'" in text


def test_subfolder_is_judged_by_request_root(absorb, case):
    team, folder, _ = case
    subfolder = folder / "src"
    subfolder.mkdir()
    text = judge(absorb, team, subfolder, ["absorb"])
    assert text is not None
    assert f"`{folder}`" in text


def test_git_only_request_is_not_judged(absorb, case):
    team, folder, _ = case
    (folder / ".jj").rmdir()
    assert judge(absorb, team, folder, ["absorb"]) is None


@pytest.mark.parametrize("relative", ["zwt/zone", "workcrews/zone/x", "wo/other/request-one", "outside"])
def test_nonrequest_folder_is_not_judged(absorb, case, tmp_path, relative):
    team, _, _ = case
    folder = tmp_path / relative if relative == "outside" else team / relative
    (folder / ".jj").mkdir(parents=True)
    assert judge(absorb, team, folder, ["absorb"]) is None


@pytest.mark.parametrize("option", ["--help", "-h", "-ih"])
def test_help_is_not_judged(absorb, case, option):
    team, folder, _ = case
    assert judge(absorb, team, folder, ["absorb", option]) is None


def test_help_after_separator_is_a_fileset(absorb, case):
    team, folder, _ = case
    assert judge(absorb, team, folder, ["absorb", "--", "--help"]) is not None


@pytest.mark.parametrize("bad_record", [
    "missing", "unreadable", "invalid-json", "list", "no-workspace", "no-bookmark", "number-bookmark",
    "quote-bookmark", "space-bookmark", "dash-bookmark", "trailing-dash-bookmark", "dotdot-bookmark", "wrong-tree", "number-tree",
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
        record.write_text(json.dumps(data))
    text = judge(absorb, team, folder, ["absorb", "--into", "zone/zone..@"])
    assert text is not None
    assert str(record) in text
