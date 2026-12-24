# codechi:test zit
"""Stage 2 restores only build changes. Stage 3 serializes each feature decision."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue import merge, restore, steps
from dan.landing.review import features, orders, records, reviewed, verdicts
from dan.testing.landing_review import review_case


@pytest.fixture
def case(shared_files):
    team, ports = review_case(shared_files)
    ports.session = "Nagatha"
    return team, ports


@pytest.mark.parametrize("module", [orders, features, reviewed])
def test_feature_writes_hold_the_landing_lock(case, monkeypatch, module):
    team, ports = case
    feature = dict(feature="feat", done=False, tagged=True, landed=[], rounds=[dict(n=1, wos=["w"], reviewed={})])
    records.save_feature(team, feature, ports=ports)
    saved = []

    def save(t, row, *, ports):
        assert ports.files.lock(t.dir / "lock", timeout=0) is None
        saved.append(row)

    monkeypatch.setattr(module, "save_feature", save)
    args = SimpleNamespace(feature="feat")
    if module is orders:
        orders.tag_wo(team, {"wo": "w"}, "feat", [], ports=ports)
        assert saved[0]["tagged"]
    elif module is features:
        monkeypatch.setattr(features, "open_tagged", Mock(return_value=["w"]))
        features.cmd_feature_done(team, args, ports=ports)
        assert saved[0]["done"]
    else:
        reviewed.cmd_reviewed(team, args, ports=ports)
        assert "Nagatha" in saved[0]["rounds"][-1]["reviewed"]
    assert len(saved) == 1
    token = ports.files.lock(team.dir / "lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


@pytest.mark.parametrize("actor", ["Perkins", "Builder", ""])
def test_nonowner_cannot_complete_a_round(case, actor):
    team, ports = case
    ports.session = actor
    feature = dict(feature="feat", done=False, tagged=True, landed=[], rounds=[dict(n=1, wos=["w"], reviewed={})])
    records.save_feature(team, feature, ports=ports)
    with pytest.raises(SystemExit) as refused:
        reviewed.cmd_reviewed(team, SimpleNamespace(feature="feat"), ports=ports)
    assert refused.value.code == 5 and records.load_feature(team, "feat", ports=ports) == feature


def test_only_reviewed_queue_entry_is_released(case):
    team, ports = case
    for name in ("one", "two"):
        ports.files.write_text(team.dir / f"queue/{name}.json", json.dumps(dict(wos=[name], review="pending")))
        row = dict(stage=3, wo=name, state="land" if name == "two" else "pending")
        ports.files.write_text(team.dir / f"reviews/{name}.json", json.dumps(row))
    verdicts.release_reviewed_entry(team, "two", ports=ports)
    assert [json.loads(ports.files.read_text(team.dir / f"queue/{name}.json"))["review"]
            for name in ("one", "two")] == ["pending", "land"]


@pytest.mark.parametrize("present", [True, False])
def test_review_note_names_after_command_or_missing_path(case, present):
    team, ports = case
    ledger = team.root / "ledger"
    team.cfg.update(guard_ledger=str(ledger), docs={"after": "make public-docs"})
    if present:
        ports.files.ensure_folder(ledger / "changelog")
        ports.files.write_text(ledger / "changelog/w.md", "entry")
    text = verdicts.review_entry_notice(team, "w", ports=ports)
    assert "make public-docs" in text if present else "changelog/w.md" in text and str(ledger) in text


@pytest.mark.parametrize("changed,expected", [({"old"}, []), ({"old", "Cargo.lock"}, ["Cargo.lock"])])
def test_build_restores_only_new_changes(case, monkeypatch, changed, expected):
    _, ports = case
    monkeypatch.setattr(restore, "changed_tracked", Mock(return_value=changed))
    monkeypatch.setattr(restore, "git", Mock())
    monkeypatch.setattr(restore, "out", Mock(return_value="tip"))
    assert restore.restore_build_changes(dict(tree="tree", wo="w"), {"old"}, ports=ports) == expected
    if expected:
        restore.git.assert_called_once_with(ports, "tree", "checkout", "-q", "HEAD", "--", "Cargo.lock")
    else:
        restore.git.assert_not_called()


@pytest.mark.parametrize("path,value,stale", [
    ("app/Cargo.toml", 'version="1"', False), ("other/Cargo.toml", 'version="2"', False),
    ("app/sub/Cargo.toml", 'version="2"', True), ("app/Cargo.toml", 'version="1"\ndescription="new"', False),
])
def test_lock_requires_changed_input_under_its_directory(case, monkeypatch, path, value, stale):
    team, ports = case
    monkeypatch.setattr(restore, "own_base", Mock(return_value="base"))
    monkeypatch.setattr(restore, "changed_files", Mock(return_value=[path]))
    source = lambda text: SimpleNamespace(returncode=0, stdout="[package]\n" + text)
    monkeypatch.setattr(restore, "git", Mock(side_effect=[source('version="1"'), source(value)]))
    locks = ["app/Cargo.lock"]
    assert restore.made_stale(team, {"tree": "tree"}, locks, ports=ports) == (locks if stale else [])


@pytest.mark.parametrize("files,detail", [("", "local changes"), ("src/a", "conflicts in:\nsrc/a")])
def test_merge_failure_names_conflict_or_git_refusal(case, monkeypatch, files, detail):
    _, ports = case
    monkeypatch.setattr(merge, "out", Mock(return_value=files))
    result = SimpleNamespace(stderr="local changes", stdout="")
    assert detail in merge.merge_failure("tree", result, ports=ports)


@pytest.mark.parametrize("cause", ["disk", "cache"])
def test_stage_records_resource_stop_in_submission_order(case, monkeypatch, capsys, cause):
    team, ports = case
    rec = {"tree": "tree", "wo": "w"}
    for name, result in dict(changed_tracked=set(), restore_build_changes=[], team_env={}, made_stale=[]).items():
        monkeypatch.setattr(steps, name, Mock(return_value=result))
    monkeypatch.setattr(steps, "no_check_judge", lambda *args: args[-1])

    def run(*args, on_result, **kwargs):
        on_result(dict(name="B", outcome="FAIL", seconds=1.0))
        on_result(dict(name="A", outcome="FAIL", seconds=3.04, stopped_by=cause))
        return False, ["FAIL A", "FAIL B"]

    monkeypatch.setattr(steps, "run_steps", run)
    assert not steps.stage2_steps(team, rec, [("A", "a"), ("B", "b")], "unit", ports=ports)
    assert team.wo("w")["stage2"] == [dict(step="A", result=cause, seconds=3.0, group="unit"),
                                      dict(step="B", result="fail", seconds=1.0, group="unit")]
    assert cause.upper() + ":" in capsys.readouterr().out


@pytest.mark.parametrize("code,text", [(8, ""), (2, "zone-test: SKIPPED (no check at this level)")])
@pytest.mark.parametrize("integration", [False, True])
def test_skipped_check_fails_only_for_integration_tests(case, code, text, integration):
    from dan.landing.landing.outcomes import step_outcome
    from dan.landing.landing.steps import no_check_judge

    team, ports = case
    test = "app/tests/integration/test_a.py"
    files = Mock(return_value=[test] if integration else ["app/tests/test_a.py"])
    ports.zone_integration_tests = lambda t, zone, paths: [
        path for path in paths if "integration" in path.removeprefix(f"{zone}/").split("/")[:-1]]
    reported = []
    judge = no_check_judge(ports, team, lambda name: "app", files, reported.append)
    for name in ("unit", "recheck"):
        judge(dict(name=name, outcome=step_outcome(ports, code, text), tail=[]))
    files.assert_called_once()
    assert all(row["outcome"] == ("FAIL" if integration else "SKIPPED") for row in reported)
    assert all((test in " ".join(row["tail"])) == integration for row in reported)
