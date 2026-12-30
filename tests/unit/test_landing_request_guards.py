# codechi:test zit
"""Request decisions before folder creation, removal and publication."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import remove, zit
from dan.landing.shared import findings
from dan.landing.wo_trees import cut
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.fixture
def request_case():
    ports = folder_case()
    ports.proc.programs["make"] = lambda _: (0, Result(0))
    team = RequestTeam(ports)
    ports.promotion_store = team.root / "ccwko/store"
    ports.feature_policy = SimpleNamespace(cut=Mock())
    ports.here = team.root / "bin"
    team.m["seats"] = {"orchestrator": "Orc-Dan2x"}
    team.m["land"] = {"enabled": True}
    team.zones = {"app": ["app"]}
    ports.files.ensure_folder(team.dir / "queue")
    return team, ports


@pytest.mark.parametrize("missing", ["goal", "done"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_metadata_precedes_folder_creation(request_case, missing, value, capsys):
    team, ports = request_case
    args = SimpleNamespace(zone="app", wo="w", goal="goal", done="done")
    setattr(args, missing, value)
    with pytest.raises(SystemExit) as exc:
        cut.cmd_wo_cut(ports, team, args)
    assert exc.value.code == 5 and f"--{missing}" in capsys.readouterr().err
    assert not ports.files.exists(team.root / "wo/app/w") and not ports.files.exists(team.wo_file("w"))
    assert not ports.proc.processes


def test_orc_cut_passes_request_metadata_and_prints_only_path(request_case, monkeypatch, capsys):
    team, ports = request_case
    folder = team.root / "wo/orc/w"
    create = Mock(return_value=folder)
    monkeypatch.setattr(cut, "wo_cut_folder", create)
    cut.cmd_wo_cut(ports, team, SimpleNamespace(zone="orc", wo="w", goal="g", done="d"))
    create.assert_called_once_with(ports, team, "orc", "w", None, None, "g", "d")
    assert capsys.readouterr() == (f"{folder}\n", "")


FINDING = {"where": "bin/x.py:12", "severity": 2, "owner": "land", "text": "token in log", "wo": "w"}


@pytest.mark.parametrize("joined,fails", [(False, False), (True, False), (True, True)])
def test_removal_holds_joined_findings_and_rolls_back_on_failure(request_case, monkeypatch, joined, fails):
    team, ports = request_case
    tree = team.root / "wo/land/w"
    ports.proc.programs["git"] = lambda _: (0, Result(0, str(tree).encode()))
    ports.files.ensure_folder(tree)
    ports.files.write_text(tree / "Makefile", "clean:\n")
    rec = dict(wo="w", zone="land", tree=str(tree), workspace="rwt-w")
    if joined:
        rec["joined"] = "earlier"
    held = team.dir / "security-held/land.jsonl"
    monkeypatch.setattr(remove, "read_reviews", Mock(return_value=([FINDING], [])))

    def remove_folder(repo, workspace):
        assert (repo, workspace) == (team.repo, "rwt-w")
        assert ports.files.exists(held) == joined
        if fails:
            raise SystemExit(1)
        ports.files.remove_tree(tree)

    ports.history.remove_folder = remove_folder
    if fails:
        with pytest.raises(SystemExit):
            remove.remove_request_tree(ports, team, rec)
        assert ports.files.exists(tree) and not team.notifications
        assert not ports.files.exists(held) or not ports.files.read_text(held).strip()
        return
    remove.remove_request_tree(ports, team, rec)
    assert not ports.files.exists(tree)
    if joined:
        row = json.loads(ports.files.read_text(held))
        assert row == FINDING | {"time": row["time"]}
    (to, kind, note), = team.notifications
    assert (to, kind) == ("Orc-Dan2x", "NOTE")
    assert all(part in note for part in ("sev 2", "bin/x.py:12", "owner land", "work order w"))


def test_publication_claims_each_held_finding_once(request_case):
    team, ports = request_case
    team.m["assistants"] = [{"name": "Designer", "role": "designer"}]
    folder = team.dir / "security-held"
    ports.files.ensure_folder(folder)
    ports.files.write_text(folder / "land.jsonl", json.dumps(FINDING) + "\n")
    for _ in range(2):
        findings.file_held_findings(ports, team, "land", {"change_id": "one", "commit": "S1"})
    row, = json.loads(ports.files.read_text(team.dir / "findings/one.json"))
    assert (row["id"], row["kind"], row["where"], row["severity"], row["wos"]) == (
        "one#1", "security", "bin/x.py:12", 2, ["w"])
    notices = team.notifications
    assert sorted((to, kind) for to, kind, _ in notices) == [("Designer", "NOTE"), ("Orc-Dan2x", "NOTE")]
    text = next(text for to, _, text in notices if to == "Designer")
    assert text.startswith("FINDING one#1 |")
    assert all(token in text for token in ("security", "land", "bin/x.py:12", "token in log"))
    assert not list(ports.files.glob(folder, "*.jsonl"))


@pytest.mark.parametrize("prior", ["live", "retired", "partial"])
def test_recut_requires_both_prior_fields_and_preserves_spacing(request_case, prior):
    team, ports = request_case
    goal, done = "  build\nthis  ", "  all green  "
    rec = dict(wo="w", goal=goal, zone="app")
    if prior != "partial":
        rec["done"] = done
    path = team.wo_file("w")
    team.save_record(path if prior == "live" else path.with_suffix(".retired.json"), rec)
    if prior == "partial":
        with pytest.raises(SystemExit):
            cut.cut_task(ports, team, "w", None, done)
    else:
        assert cut.cut_task(ports, team, "w", None, None) == (goal, done, prior == "live")


@pytest.mark.parametrize("zone,present", [("app", True), ("other", False), ("other", True)])
def test_recut_cannot_replace_or_move_a_folder(request_case, zone, present):
    team, ports = request_case
    team.zones["other"] = ["other"]
    rec = dict(wo="w", zone="app", goal="goal", done="done")
    team.save_wo(rec)
    if present:
        ports.files.ensure_folder(team.root / "wo/app/w")
    with pytest.raises(SystemExit) as refusal:
        cut.cut_zone(ports, team, zone, "w", False, recut=True)
    assert refusal.value.code == 5 and team.wo("w") == rec


@pytest.mark.parametrize("jin,workspace,changed", [(False, False, ""), (False, True, " M app/a"), (True, True, "?? .test-record-unit.json")])
def test_join_protects_sparse_changes_and_jin_records(request_case, monkeypatch, capsys, jin, workspace, changed):
    from dan.landing.folders import join

    team, ports = request_case
    team.m["land"] = {"enabled": True, "root_files": ["jin.toml"] if jin else []}
    rec = dict(wo="w", zone="app", tree="/tree")
    if workspace:
        rec["workspace"] = "rwt-w"
    team.save_wo(rec)
    observer = Mock(return_value=changed)
    monkeypatch.setattr(join, "uncommitted", observer)
    with pytest.raises(SystemExit) as refused:
        join.cmd_join(ports, team, SimpleNamespace(wo="w"))
    assert refused.value.code == 5 and team.wo("w") == rec
    if workspace:
        observer.assert_called_once_with(ports, rec, except_records=not jin)
        assert changed in capsys.readouterr().err
    else:
        observer.assert_not_called()
        assert "not a request folder" in capsys.readouterr().err


@pytest.mark.parametrize("command", ["join", "zit"])
def test_landing_off_refuses_folder_commands_before_reading_request(request_case, capsys, command):
    from dan.landing.folders import join

    team, ports = request_case
    team.m["land"] = {}
    with pytest.raises(SystemExit) as refused:
        (join.cmd_join if command == "join" else zit.cmd_zit)(ports, team, SimpleNamespace())
    assert refused.value.code == 5 and not ports.proc.processes
    assert capsys.readouterr() == ("", f"{command} needs [land] enabled = true\n")


def test_partner_conflict_names_path_and_leaves_no_request(request_case, monkeypatch, capsys):
    from dan.model.errors import JjError

    team, ports = request_case
    conflict = JjError("partner conflict in app/a.txt")
    conflict.answer = {"exit": 3}
    ports.cut_partners = Mock(side_effect=conflict)
    create = Mock()
    monkeypatch.setattr(cut, "wo_cut_folder", create)
    args = SimpleNamespace(zone="app", wo="A", goal="goal", done="done", with_=["lib/L"])
    with pytest.raises(SystemExit) as failure:
        cut.cmd_wo_cut(ports, team, args)
    assert failure.value.code == 3
    assert capsys.readouterr() == ("", "wo-cut A: partner conflict in app/a.txt\n")
    ports.cut_partners.assert_called_once_with(team, "app", "A", ["lib/L"])
    create.assert_not_called()
    assert not ports.files.exists(team.wo_file("A"))
    assert not ports.files.exists(team.root / "wo/app/A")
