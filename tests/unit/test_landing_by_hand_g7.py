# codechi:test zut
from pathlib import Path

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.publication import gate
from dan.testing.landing_folders import folder_case

FAULT = "ccjin prove hung: Ting wedged machine-wide"
OUTPUT = "g7-by-hand-tip.log"
COMPLETE = {"name": "by-hand-g7", "detail": FAULT, "file": {"name": OUTPUT, "size": 42}}
REFUSED_INCOMPLETE = "--detail <tool fault> --file <output file>"
REFUSED_AS_TODAY = "G8: run g7-run at tip before publishing"


@pytest.mark.parametrize(
    "records, result_ids, published_by_hand, said",
    [
        ([COMPLETE], None, True, "by-hand"),
        ([], None, False, REFUSED_AS_TODAY),
        ([{**COMPLETE, "detail": "", "file": None}], None, False, REFUSED_INCOMPLETE),
        ([{**COMPLETE, "file": None}], None, False, REFUSED_INCOMPLETE),
        ([{**COMPLETE, "detail": ""}], None, False, REFUSED_INCOMPLETE),
        ([COMPLETE], ["failed-run"], False, REFUSED_AS_TODAY),
    ],
    ids=[
        "by-hand-evidence-publishes",
        "no-evidence-refused",
        "no-fault-no-file-refused",
        "fault-without-file-refused",
        "file-without-fault-refused",
        "failed-g7-not-overridden",
    ],
)
def test_pass_without_g7_run_publishes_only_on_by_hand_evidence(
    monkeypatch, capsys, records, result_ids, published_by_hand, said
):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    ports.git_history.init(str(team.repo))
    base = ports.git_history.commit(str(team.repo), "base", allow_empty=True)
    ports.git_history.checkout(str(team.repo), base, detached=True)
    team.lab = False
    team.local_only = True
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}, "local_only": True}
    tip = "tip"
    ports.history.wuji.trees[tip] = {}
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    asked = []

    def command(args, cwd):
        asked.append(args)
        return {"ok": True, "records": records, "missing": []}

    ports.history.wuji.command = command
    published = []

    def publish(folder, base, integration, expected):
        published.append(expected)
        return tip

    ports.history.publish = publish
    rec = {"change_id": "A", "commit": "squash", "zone": "app"}
    if result_ids is not None:
        rec["result_ids"] = result_ids

    def attempt():
        return gate.publish(
            ports, team, rec, team.repo, "base", recheck=False, passed=True, comments=False, no_new_failure=False
        )

    if published_by_hand:
        assert attempt() == ([], None, tip)
        assert published == ["base"]
        assert ports.history.wuji.evidence[tip] == {"g7-passed"}
    else:
        with pytest.raises(SystemExit) as stop:
            attempt()
        assert stop.value.code == 3
        assert published == [] and tip not in ports.history.wuji.evidence
    assert asked == ([] if result_ids else [["evidence", "list", tip]])
    printed = capsys.readouterr()
    text = printed.out + printed.err
    assert said in text
    if published_by_hand:
        assert FAULT in text and OUTPUT in text
