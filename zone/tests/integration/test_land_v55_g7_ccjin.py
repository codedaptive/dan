"""G7 selects integration checks and publishes their receipts with real jj."""
import importlib
import json
from pathlib import Path
import shlex
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-g4-ccjin-setup")
repository_seed = setup.repository_seed
g7_box = setup.g7_box
pytestmark = setup.pytestmark


@pytest.mark.parametrize("g7_box, expected, no_checks, version", [
    (("cover", None, "0.3.0"), "ccjin run --level integration .", [], "0.3.0"),
    (("cover", None, "0.4.0"), "ccjin run --level integration app/a.txt", [], "0.4.0"),
    (("cover", "glob", "0.3.0"), "ccjin run --level integration .", [], "0.3.0"),
    (("cover", "glob", "0.4.0"), "ccjin run --level integration app/a.txt", [], "0.4.0"),
    (("cover", "[]", "0.3.0"), "ccjin run --level integration .", [], "0.3.0"),
    (("cover", "[]", "0.4.0"), "ccjin run --level integration app/a.txt", [], "0.4.0"),
    (("cover-empty", None, "0.4.0"), None, ["app"], "0.4.0"),
    (("cover-delete", None, "0.4.0"), "ccjin run --level integration app/a.txt app-integration", [], "0.4.0"),
    (("cover-delete-only", None, "0.4.0"), "ccjin run --level integration app-integration", [], "0.4.0"),
    (("cover-repo", None, "0.4.0"), "ccjin run --level integration app/a.txt repo-integration", [], "0.4.0"),
    (("non-ccjin", None), "zone-tool job submit", [], None),
    (("comment-only", None), "held-comment", [], None),
], indirect=["g7_box"], ids=["folder-030", "folder-040", "glob-030", "glob-040", "ids-030", "ids-040",
                             "folder-no-check-040", "deleted-040", "delete-only-040", "no-covers-040",
                             "non-ccjin", "held-comment"])
def test_land_change_ccjin_g7(g7_box, expected, no_checks, version):
    box, change, log = g7_box
    if expected == "held-comment":
        cl = setup.sets_setup.helpers.cl
        prior = {path for path in box.land_dir.rglob("*") if path.is_file()}
        with patch.dict("os.environ", box.env, clear=True):
            cl.hold_receipts(cl.Team(box.manifest), {"validation/jin/held.json": b"held G9\n"})
        held_files = {path: path.read_bytes() for path in box.land_dir.rglob("*") if path.is_file() and path not in prior}
        assert held_files
        box.land("land-change", change)
        assert change in [json.loads(line)["change_id"] for line in (box.land_dir / "v55-published.jsonl").read_text().splitlines()]
        assert all(path.is_file() and path.read_bytes() == data for path, data in held_files.items())
        return
    box.land("land-change", change)
    record = json.loads((box.land_dir / "v55-landing.json").read_text())
    commands = [step["command"] for step in record["g7"]]
    assert (record["g7_no_checks"] if version else record.get("g7_no_checks", [])) == no_checks
    assert record["g7"][0]["step"] == "compile app (app)"
    assert "ZONE_CHECK_CMD=true" in commands[0] and "g7-check app=app" in commands[0]
    if expected == "zone-tool job submit":
        assert sum(expected in command for command in commands) == 1
        assert not log.exists()
        return
    assert all("zone-test-one" not in command and "zone-tool job submit" not in command for command in commands)
    if expected:
        words = [shlex.split(command) for command in commands]
        runs = [["ccjin", *word[at + 1:-1]] for word in words for at, part in enumerate(word)
                if Path(part).name == "ccjin" and word[at + 1:at + 2] == ["run"]]
        assert runs.count(expected.split()) == 1
        assert all("app/b.txt" not in word for word in words)
    else:
        assert all("ccjin run" not in command for command in commands)
    box.land("g7-run")
    calls = [json.loads(line)["argv"] for line in log.read_text().splitlines()] if log.exists() else []
    if version == "0.4.0":
        selectors = expected.split()[4:] if expected else ["app/a.txt"]
        assert ["status", "--level", "integration", *selectors, "--json"] in calls
    if expected:
        assert expected.split()[1:] in calls
    else:
        assert all(call[0] != "run" for call in calls)


@pytest.mark.parametrize("g7_box, zones, name", [
    (("cover", None, "0.4.0"), [], "ccjin integration"),
    (("cover", None, "0.4.0"), ["app", "lib"], "ccjin integration (app, lib)"),
], indirect=["g7_box"], ids=["no-zones", "two-zones"])
def test_ccjin_g7_step_name(g7_box, zones, name):
    box, change, _ = g7_box
    box.land("land-change", change)
    cl = setup.sets_setup.helpers.cl
    with patch.dict("os.environ", box.env, clear=True):
        steps, _ = cl.ccjin_g7_steps(cl.Team(box.manifest), box.team / "jj-integration", zones, ["app/a.txt"])
    assert steps[0][0] == name


@pytest.mark.parametrize("g7_box, case", [
    (("integration-check", None), "g7-changes"),
    (("integration-check", None), "held-only"),
    (("integration-check", None), "overlap"),
    (("integration-check", None), "nothing"),
    (("integration-check", None), "fail"),
    (("integration-check", None), "refused"),
    (("no-g7", None), "no-steps-held"),
], indirect=["g7_box"], ids=["g7-changes", "held-only", "overlap", "nothing", "fail", "refused", "no-steps-held"])
def test_land_verdict_commits_g7_receipts(g7_box, case):
    box, change, _ = g7_box
    box.land("land-change", change)
    before = box.commit_id("integration")
    old_base = box.commit_id("main")
    folder = box.team / "jj-integration"
    held_files = {}
    if case in ("held-only", "overlap", "fail", "refused", "no-steps-held"):
        cl = setup.sets_setup.helpers.cl
        hold = getattr(cl, "hold_receipts", None)
        assert callable(hold), "the tool must provide hold_receipts"
        prior = {path for path in box.land_dir.rglob("*") if path.is_file()}
        with patch.dict("os.environ", box.env, clear=True):
            team = cl.Team(box.manifest)
            hold(team, {"validation/jin/held.json": b"held G9\n", "validation/jin/keep.json": b"held value\n"})
        held_files = {path: path.read_bytes() for path in box.land_dir.rglob("*") if path.is_file() and path not in prior}
        assert held_files, "the held file set must be stored under the team's land directory"
    if case in ("g7-changes", "overlap", "fail"):
        (folder / "validation/jin/keep.json").write_text("g7 changed\n")
        (folder / "validation/jin/old.json").unlink()
        (folder / "validation/jin/g7.json").write_text("g7 new\n")
        (folder / "app/a.txt").write_text("outside receipts\n")
    if case == "no-steps-held":
        record = json.loads((box.land_dir / "v55-landing.json").read_text())
        assert record["g7"] == []
        assert "g7_no_checks" not in record
        box.land("land-verdict", "pass")
        assert box.commit_id("main") == before
        assert all(path.is_file() and path.read_bytes() == data for path, data in held_files.items())
        return
    if case == "refused":
        box.git("update-ref", "refs/heads/main", f"{old_base}^")
        box.land("land-verdict", "pass", expected=3)
        assert all(path.is_file() and path.read_bytes() == data for path, data in held_files.items())
        return
    if case == "fail":
        box.land("land-verdict", "fail", "--failure", "app/a.txt:1 bad")
        assert box.commit_id("main") == old_base
        assert all(path.is_file() and path.read_bytes() == data for path, data in held_files.items())
        assert box.jj("log", "--no-graph", "-r", "::integration", "-T", 'description ++ "\\n"').stdout.splitlines().count("receipts: G7") == 0
        return
    box.land("land-verdict", "pass")
    base = box.commit_id("main")
    if case == "nothing":
        assert base == before
        return
    assert box.jj("log", "--no-graph", "-r", base, "-T", "description").stdout.strip() == "receipts: G7"
    assert box.commit_id("integration") == base
    positions = json.loads((box.land_dir / "v55-positions.json").read_text())["refs"]
    assert positions["refs/heads/integration"] == base
    assert all(not path.exists() for path in held_files)
    expected = {
        "g7-changes": ["A\tvalidation/jin/g7.json", "M\tvalidation/jin/keep.json", "D\tvalidation/jin/old.json"],
        "held-only": ["A\tvalidation/jin/held.json", "M\tvalidation/jin/keep.json"],
        "overlap": ["A\tvalidation/jin/g7.json", "A\tvalidation/jin/held.json", "M\tvalidation/jin/keep.json", "D\tvalidation/jin/old.json"],
    }
    assert box.git("diff", "--name-status", before, base).stdout.splitlines() == expected[case]
    assert box.git("show", f"{base}:validation/jin/keep.json").stdout == ("held value\n" if case == "held-only" else "g7 changed\n")
    if held_files:
        assert box.git("show", f"{base}:validation/jin/held.json").stdout == "held G9\n"
    if case in ("g7-changes", "overlap"):
        rows = [json.loads(line) for line in (box.land_dir / "landed.log").read_text().splitlines()]
        assert any("app/a.txt" in row.get("left_out", []) for row in rows)
    assert box.jj("log", "--no-graph", "-r", '(visible_heads() ~ ::main) & (files("validation/jin") | files("docs/_public"))',
                  "-T", 'commit_id ++ "\\n"', cwd=folder).stdout == ""


def test_commit_g7_receipts_ccwuji(ccwuji_sandbox, tmp_path, monkeypatch, capsys):
    cfg, command, _, make_repo = ccwuji_sandbox
    cl = setup.sets_setup.helpers.cl
    repo = make_repo("Test", ["app"], ["integration"])
    monkeypatch.chdir(repo)
    folder = tmp_path / "integration"
    command(repo, "git", "worktree", "add", str(folder), "integration")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nhistory = "ccwuji"\nv55 = true\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest)
    cl.hold_receipts(team, {"validation/jin/held.json": b"held\n"})
    (folder / "validation/jin").mkdir(parents=True)
    (folder / "validation/jin/new.json").write_bytes(b"new\n")
    (folder / "app/file").write_text("outside\n")
    captured = {}

    def commit_files(path, paths, message, **kwargs):
        captured.update(folder=path, paths=set(paths), message=message,
                        contents={name: (path / name).read_bytes() for name in paths})
        return "g7-commit"

    monkeypatch.setattr(cl.codeteam_jj, "commit_files", commit_files)
    jj = Mock(side_effect=cl.codeteam_jj.JjError("jj must not run"))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    error = None
    try:
        cl.commit_g7_receipts(team, {"change_id": "change"}, folder, cfg)
    except cl.codeteam_jj.JjError as failure:
        error = failure
    assert error is None
    assert captured == {"folder": folder, "paths": {"validation/jin/new.json", "validation/jin/held.json"},
                        "message": "receipts: G7", "contents": {"validation/jin/new.json": b"new\n",
                                                                   "validation/jin/held.json": b"held\n"}}
    assert "land-verdict: left out of the receipts commit: app/file" in capsys.readouterr().out
    jj.assert_not_called()
