"""Findings route into per-zone fix-forward and backlog docs records."""
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("finding_support", Path(__file__).with_name("land-v55-finding-support.py"))
support = importlib.util.module_from_spec(spec)
spec.loader.exec_module(support)
team_factory = support.team_factory
route_team = support.route_team
_args = support._args
_published = support._published
_backlog_team = support._backlog_team
sets_setup = importlib.import_module("land-v55-sets-setup")
sandbox = sets_setup.sandbox
repository_seed = sets_setup.repository_seed

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="zone integration group only"
)


def test_severity_three_findings_share_daily_order(team_factory):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone"))
    first_calls = list(team.notify.call_args_list)
    paths = list((team.dir / "fix-forward").glob("app-*.json"))
    first_record = json.loads(paths[0].read_text()) if len(paths) == 1 else None
    cl.cmd_finding(team, _args("changetwo"))
    assert len(first_calls) == 1
    recipient, kind, text = first_calls[0].args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changeone#1")
    assert len(paths) == 1
    assert str(paths[0]) in text
    assert first_record["fixes"] == ["changeone#1"]
    assert team.notify.call_args_list == first_calls
    assert json.loads(paths[0].read_text())["fixes"] == ["changeone#1", "changetwo#1"]
    for change in ("changeone", "changetwo"):
        assert [row["id"] for row in json.loads((team.dir / "findings" / f"{change}.json").read_text())] == [f"{change}#1"]


def test_severity_two_finding_sends_separate_order(team_factory):
    cl, team = team_factory(True)
    _published(team)
    cl.cmd_finding(team, _args("changeone"))
    cl.cmd_finding(team, _args("changetwo", severity=2))
    assert len(team.notify.call_args_list) == 2
    recipient, kind, text = team.notify.call_args_list[1].args
    assert (recipient, kind) == ("Coord-app", "REQUEST")
    assert text.startswith("FIX-FORWARD changetwo#1")
    assert "squash app --fixes changetwo#1" in text
    paths = list((team.dir / "fix-forward").glob("app-*.json"))
    assert len(paths) == 1
    assert json.loads(paths[0].read_text())["fixes"] == ["changeone#1"]


def test_backlog_severity_three_findings_share_daily_order(team_factory):
    cl, team = _backlog_team(team_factory)
    cl.cmd_finding(team, _args("v54-backlog-A", zone="A"))
    first_calls = list(team.notify.call_args_list)
    paths = list((team.dir / "fix-forward").glob("A-*.json"))
    cl.cmd_finding(team, _args("v54-backlog-A", zone="A"))
    assert len(first_calls) == 1
    recipient, kind, text = first_calls[0].args
    assert (recipient, kind) == ("Coord-A", "REQUEST")
    assert text.startswith("FIX-FORWARD v54-backlog-A#1")
    assert len(paths) == 1
    assert str(paths[0]) in text
    assert "land <wo> --fixes" in text
    assert team.notify.call_args_list == first_calls
    assert json.loads(paths[0].read_text())["fixes"] == ["v54-backlog-A#1", "v54-backlog-A#2"]


@pytest.mark.parametrize(
    "backlog, features, zone, where, filer, recipient, prefix, fixes",
    [
        pytest.param(False, ["changeone"], "app", None, "Nagatha", "Kong", "FIX-FORWARD changeone#1",
                     ["changeone#1"], id="v55-starts"),
        pytest.param(False, ["changeone", "changetwo"], "app", None, "Nagatha", "Kong", "FIX-FORWARD changeone#1",
                     ["changeone#1", "changetwo#1"], id="v55-joins"),
        pytest.param(False, ["changeone"], "app", None, "Kong", None, "FIX-FORWARD changeone#1",
                     ["changeone#1"], id="v55-kong-starts"),
        pytest.param(True, ["v54-backlog-A"], "A", None, "Kong", None, "FIX-FORWARD v54-backlog-A#1",
                     ["v54-backlog-A#1"], id="backlog-starts"),
        pytest.param(True, ["v54-backlog-A", "v54-backlog-A"], "A", None, "Kong", None, "FIX-FORWARD v54-backlog-A#1",
                     ["v54-backlog-A#1", "v54-backlog-A#2"], id="backlog-joins"),
        pytest.param(False, ["changeone"], "app", "docs/design/x.md:1", "Kong", "Coord-app", "FIX-FORWARD changeone#1",
                     None, id="v55-spec-doc"),
    ],
)
def test_comment_finding_joins_docs_order(team_factory, monkeypatch, capsys, backlog, features, zone, where,
                                          filer, recipient, prefix, fixes):
    if backlog:
        cl, team = _backlog_team(team_factory)
    else:
        cl, team = team_factory(True)
        _published(team)
    monkeypatch.setenv("CODETEAM_SESSION", filer)
    capsys.readouterr()
    stderr = []
    for feature in features:
        cl.cmd_finding(team, _args(feature, kind="comment", zone=zone, where=where))
        stderr.append(capsys.readouterr().err)

    record = team.dir / "fix-forward" / f"docs-{zone}.json"
    if fixes is None:
        assert not record.exists()
    else:
        assert json.loads(record.read_text())["fixes"] == fixes
        if not backlog:
            assert not list((team.dir / "fix-forward").glob("app-*.json"))
    if recipient is None:
        assert not team.notify.call_args_list
        text = stderr[0]
        assert prefix in text
    else:
        assert len(team.notify.call_args_list) == 1
        actual_recipient, kind, text = team.notify.call_args_list[0].args
        assert (actual_recipient, kind) == (recipient, "REQUEST")
        assert text.startswith(prefix)
    if fixes is not None:
        assert str(record) in text
        if backlog:
            assert "land <wo> --fixes <id> for each id in that record" in text
        if len(fixes) > 1:
            assert fixes[-1] in stderr[-1] and str(record) in stderr[-1]


@pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed")
def test_v55_docs_request_route_joins_real_folder(route_team):
    cl, team = route_team
    cl.cmd_finding(team, _args("changeone", kind="comment"))
    recipient, kind, text = team.notify.call_args.args
    assert (recipient, kind) == ("Kong", "REQUEST")
    cut = re.search(r"\bwo-cut\s+(\S+)\s+(<wo>)", text)
    join = re.search(r"\bjoin\s+(<wo>)", text)
    assert cut is not None, text
    assert join is not None, text
    assert cut.group(1) == "app"
    assert "squash app --fixes changeone#1" in text
    wo = "app-comment-fixes"
    cl.cmd_wo_cut(team, SimpleNamespace(zone=cut.group(1), wo=cut.group(2).replace("<wo>", wo)))
    folder = Path(team.wo(wo)["tree"])
    (folder / "app" / "x.py").write_text("# fixed comment\n")
    subprocess.run(["/opt/homebrew/bin/jj", "commit", "-m", "fix comment"], cwd=folder,
                   env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))), check=True, capture_output=True, text=True)
    cl.cmd_join(team, SimpleNamespace(wo=join.group(1).replace("<wo>", wo)))
    assert not folder.exists()
    assert not team.wo_file(wo).exists()
    retired = json.loads((team.dir / "wo" / f"{wo}.retired.json").read_text())
    assert retired["joined"]
    assert retired["removed_by"] == "join"


@pytest.mark.parametrize("receipt,ccjin,what,refused", [
    ("2884a7a6bc875e1b", True, "broken", False),
    ("none", True, "broken", False),
    (None, False, "broken", False),
    (None, True, "broken", False),
    (None, True, "Reason: code-wrong", True),
])
def test_finding_receipt(sandbox, monkeypatch, receipt, ccjin, what, refused):
    box = sandbox
    processes = []
    popen = subprocess.Popen
    def track(*args, **kwargs):
        process = popen(*args, **kwargs)
        if kwargs.get("shell"):
            processes.append(process)
        return process
    monkeypatch.setattr(subprocess, "Popen", track)
    box.env["CODETEAM_SESSION"] = "Reviewer"
    box.land_dir.mkdir(parents=True, exist_ok=True)
    if ccjin:
        box.manifest.write_text(box.manifest.read_text().replace('root_files = ["README.md"]',
                                                                'root_files = ["README.md", "jin.toml"]'))
    (box.land_dir / "v55-published.jsonl").write_text(json.dumps({"change_id": "changeone", "commit": "commit123"}) + "\n")
    argv = ["finding", "changeone", "--zone", "app", "--where", "app/a.txt:1", "--severity", "2",
            "--kind", "spec", "--what", what]
    if receipt is not None:
        argv += ["--receipt", receipt]
    result = box.land(*argv, expected=5 if refused else 0)
    for process in processes:
        process.wait()
    path = box.land_dir / "findings/changeone.json"
    if refused:
        assert "--receipt" in result.stderr
        assert not path.exists()
    else:
        row = json.loads(path.read_text())[0]
        if ccjin:
            assert "receipt" in row
            assert row["receipt"] == receipt
        else:
            assert "receipt" not in row


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
