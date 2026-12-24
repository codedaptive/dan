# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import dan.integration.batch_verdict as verdict_module


def _setup(tmp_path, monkeypatch):
    team = SimpleNamespace(repo=tmp_path / "repo")
    kept = [(tmp_path / "a.json", {"tips": [["a", "ta"], ["a2", "ta2"]]}),
            (tmp_path / "b.json", {"tips": [["b", "tb"]]}),
            (tmp_path / "c.json", {"tips": [["c", "tc"]]})]
    diffs = {"base...ta": '--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n+x\n',
             "base...ta2": '--- a/a2.py\n+++ b/a2.py\n@@ -3 +3 @@\n+x\n',
             "base...tb": '--- a/b.py\n+++ b/b.py\n@@ -7 +7 @@\n+x\n',
             "base...tc": '--- a/c.py\n+++ b/c.py\n@@ -2 +2 @@\n+x\n'}
    def out(repo, diff, context, revision):
        assert (repo, diff, context) == (team.repo, "diff", "-U0")
        return diffs[revision]
    land = SimpleNamespace(out=Mock(side_effect=out), entry_members=lambda entry: entry["tips"])
    run = {"base": "base", "commit": "batch", "rows": [], "results": [
        {"name": "pass", "outcome": "PASS", "frames": [["a.py", 1]]},
        {"name": "fail", "outcome": "FAIL", "frames": [["b.py", 7], ["b.py", 7]]}]}
    landed, sent, finding = Mock(return_value=True), Mock(), Mock()
    monkeypatch.setattr(verdict_module, "batch_landed", landed)
    monkeypatch.setattr(verdict_module, "batch_send_back", sent)
    monkeypatch.setattr(verdict_module, "batch_fix_finding", finding)
    return team, land, kept, run, landed, sent, finding


@pytest.mark.parametrize("frames,outcome,sends,remaining", [
    pytest.param([["b.py", 7], ["b.py", 7]], "FAIL", [(1, [["b.py", 7]])], [0, 2], id="deduplicated-match"),
    pytest.param([["a2.py", 3]], "FAIL", [(0, [["a2.py", 3]])], [1, 2], id="second-member"),
    pytest.param([["b.py", 7]], "SKIPPED", [], [0, 1, 2], id="skipped-matching-lands"),
    pytest.param([["other.py", 1]], "SKIPPED", [], [0, 1, 2], id="pass-and-skipped-land"),
])
def test_matching_entry_is_sent_back_and_rest_land(tmp_path, monkeypatch, frames, outcome, sends, remaining):
    team, land, kept, run, landed, sent, finding = _setup(tmp_path, monkeypatch)
    run["results"][1].update(frames=frames, outcome=outcome)
    assert verdict_module.batch_verdict(team, land, kept, run) is True
    assert [(call.args[:3], [row["name"] for row in call.args[3]["results"]], call.args[4])
            for call in sent.call_args_list] == [((team, land, kept[index]), ["fail"], hits) for index, hits in sends]
    landed.assert_called_once_with(team, land, [kept[index] for index in remaining], run)
    finding.assert_not_called()
    if sends and sends[0][0] == 1:
        assert {call.args[3] for call in land.out.call_args_list} == {"base...ta", "base...ta2", "base...tb", "base...tc"}


def test_no_match_lands_every_entry_and_opens_fix_finding(tmp_path, monkeypatch):
    team, land, kept, run, landed, sent, finding = _setup(tmp_path, monkeypatch)
    run["results"][1]["frames"] = [["other.py", 100]]
    assert verdict_module.batch_verdict(team, land, kept, run) is True
    sent.assert_not_called()
    landed.assert_called_once_with(team, land, kept, run)
    assert finding.call_count == 1
    assert finding.call_args.args[:3] == (team, land, kept)
    assert [row["name"] for row in finding.call_args.args[3]["results"]] == ["fail"]


def test_mixed_failures_send_only_the_matching_step_and_frames_to_entry(tmp_path, monkeypatch):
    team, land, kept, run, landed, sent, finding = _setup(tmp_path, monkeypatch)
    kept = kept[:2]
    run["results"] = [
        {"name": "S1", "outcome": "FAIL", "frames": [["a.py", 1]], "failing": ["test_a"]},
        {"name": "S2", "outcome": "FAIL", "frames": [], "failing": ["test_b"]},
    ]
    assert verdict_module.batch_verdict(team, land, kept, run) is True
    assert sent.call_count == 1
    args = sent.call_args.args
    assert args[:3] == (team, land, kept[0])
    assert [row["name"] for row in args[3]["results"]] == ["S1"]
    assert args[4] == [["a.py", 1]]
    landed.assert_called_once_with(team, land, [kept[1]], run)
    assert finding.call_count == 1
    args = finding.call_args.args
    assert args[:3] == (team, land, kept)
    assert [row["name"] for row in args[3]["results"]] == ["S2"]


def test_landing_refusal_is_returned(tmp_path, monkeypatch):
    team, land, kept, run, landed, sent, finding = _setup(tmp_path, monkeypatch)
    landed.return_value = False
    assert verdict_module.batch_verdict(team, land, kept, run) is False


@pytest.mark.parametrize("failure, remaining", [
    pytest.param(None, [0, 1, 2], id="refused-alone"),
    pytest.param([["b.py", 7]], [0, 2], id="refused-beside-matched-fail"),
    pytest.param([["other.py", 100]], [0, 1, 2], id="refused-beside-unmatched-fail"),
])
def test_refused_step_holds_batch(tmp_path, monkeypatch, failure, remaining):
    team, land, kept, run, landed, sent, finding = _setup(tmp_path, monkeypatch)
    held = Mock()
    monkeypatch.setattr(verdict_module, "batch_held", held, raising=False)
    run["results"] = [run["results"][0], {"name": "refused", "outcome": "REFUSED",
                                               "refused": "tool fault", "frames": [["b.py", 7]]}]
    if failure is not None:
        run["results"].append({"name": "fail", "outcome": "FAIL", "frames": failure})
    assert verdict_module.batch_verdict(team, land, kept, run) is True
    if remaining == [0, 2]:
        sent.assert_called_once()
        args = sent.call_args.args
        assert args[:3] == (team, land, kept[1])
        assert [result["name"] for result in args[3]["results"]] == ["fail"]
        assert args[4] == [["b.py", 7]]
    else:
        sent.assert_not_called()
    if failure == [["other.py", 100]]:
        finding.assert_called_once()
        args = finding.call_args.args
        assert args[:3] == (team, land, kept)
        assert [result["name"] for result in args[3]["results"]] == ["fail"]
    else:
        finding.assert_not_called()
    landed.assert_not_called()
    held.assert_called_once_with(team, land, [kept[index] for index in remaining], run)
