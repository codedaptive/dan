# codechi:test zit
"""Human and JSON output distinguish feature findings from sent-back changes."""
import json
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from dan.landing.approval.inspect import cmd_show
from dan.landing.findings import listing
from dan.landing.review.findings import cmd_findings
from dan.landing.shared.records import team_type
from dan.paths.landing import PUBLISHED_FILE
from land_review_cases import review_ports  # noqa: F401
from landing_cases import memory


@pytest.fixture
def team(ports, tmp_path):
    ports.sent_back_open = Mock(side_effect=AssertionError("filtered queries must not ask for held changes"))
    return SimpleNamespace(dir=tmp_path, ports=ports)


@pytest.mark.parametrize("items,expected", [
    pytest.param([
        {"id": "feat#1", "state": "open", "severity": 2, "kind": "spec", "zone": "app", "wos": ["W1", "W2"], "by": "A", "also": ["B"], "where": "a.py:3", "what": "broken", "fixed_by": None},
        {"id": "feat#2", "state": "closed", "severity": 1, "kind": "test", "zone": "app", "wos": ["W3"], "by": "C", "also": [], "where": "b.py:4", "what": "missing", "fixed_by": "fix"},
    ], ("feat#1  open  sev 2 spec  zone app  wos W1,W2  by A+B  a.py:3: broken\n"
        "feat#2  closed  sev 1 test  zone app  wos W3  by C  b.py:4: missing  fixed by fix\n"), id="agreement-and-fix"),
    pytest.param([
        {"id": "feat#1", "state": "open", "severity": 2, "kind": "test", "zone": "app", "wos": ["W1"], "by": "G7", "also": [], "where": "G7", "what": "broken"},
        {"id": "feat#2", "state": "open", "severity": 1, "kind": "spec", "zone": "app", "wos": ["W2"], "by": "Kong", "also": [], "where": "a.py:1", "what": "missing"},
    ], ("feat#1  open  sev 2 test  zone app  wos W1  by combined integration tests  combined integration tests: broken\n"
        "feat#2  open  sev 1 spec  zone app  wos W2  by Kong  a.py:1: missing\n"), id="combined-integration-tests"),
])
def test_findings_text_names_agreement_and_fix(ports, tmp_path, monkeypatch, capsys, items, expected):
    monkeypatch.setattr("dan.landing.review.findings.load_findings", lambda team, key, *, ports: items)
    team = SimpleNamespace(dir=tmp_path)
    args = SimpleNamespace(feature="feat", open=False, zone=None, json=False)
    cmd_findings(team, args, ports=ports)
    assert capsys.readouterr().out == expected


def args(feature=None, open=False, zone=None, json=False):
    return SimpleNamespace(feature=feature, open=open, zone=zone, json=json)


def write(team, folder, name, data):
    path = team.dir / folder / f"{name}.json"
    team.ports.files.ensure_folder(path.parent)
    team.ports.files.write_text(path, json.dumps(data))


def finding(team):
    write(team, "findings", "feature", [{"id": "feature#1", "state": "open", "severity": 2,
          "kind": "bug", "zone": "app", "wos": ["wo1"], "by": "reviewer", "also": ["peer"],
          "where": "old.py:1", "what": "old problem"}])


def held(team, change="alpha", zone="app", what="new problem"):
    write(team, "sent-back", change, {"change_id": change, "commit_id": "1234567890abcdef",
          "zone": zone, "findings": [{"where": "new.py:2", "severity": 1, "what": what}],
          "time": "2026-11-14T10:00:00-06:00", "previous_approval": None})


def test_feature_text_excludes_sent_back(team, capsys):
    finding(team)
    held(team)
    cmd_findings(team, args(feature="feature"), ports=team.ports)
    assert capsys.readouterr().out == "feature#1  open  sev 2 bug  zone app  wos wo1  by reviewer+peer  old.py:1: old problem\n"


def test_v55_feature_json_excludes_sent_back(team, capsys):
    finding(team)
    held(team)
    cmd_findings(team, args(feature="feature", json=True), ports=team.ports)
    assert json.loads(capsys.readouterr().out) == {"findings": [{"id": "feature#1", "state": "open", "severity": 2, "kind": "bug", "zone": "app", "wos": ["wo1"], "by": "reviewer", "also": ["peer"], "where": "old.py:1", "what": "old problem"}], "sent_back": []}


@pytest.mark.parametrize("published, feature, expected", [
    pytest.param({"change_id": "fullchangeid123"}, "full", "fullchangeid123", id="prefix"),
    pytest.param(None, "validation", "validation", id="unknown"),
])
def test_findings_feature_key(ports, monkeypatch, published, feature, expected):
    team = SimpleNamespace()
    monkeypatch.setattr(listing, "published_change", Mock(return_value=published), raising=False)
    load = Mock(return_value=[])
    monkeypatch.setattr("dan.landing.review.findings.load_findings", load)
    cmd_findings(team, SimpleNamespace(feature=feature, open=False, zone=None, json=False), ports=ports)
    load.assert_called_once_with(team, expected, ports=ports)


def test_findings_text_names_change(ports, monkeypatch, capsys):
    team = SimpleNamespace()
    monkeypatch.setattr(listing, "published_change", Mock(return_value={"change_id": "fullchangeid123"}), raising=False)
    monkeypatch.setattr("dan.landing.review.findings.load_findings", lambda team, key, *, ports: [{"id": "fullchangeid123#1", "change_id": "fullchangeid123", "state": "open", "severity": 2, "kind": "spec", "zone": "z", "wos": [], "by": "A", "also": [], "where": "a.py:1", "what": "broken"}])
    cmd_findings(team, SimpleNamespace(feature="full", open=False, zone=None, json=False), ports=ports)
    assert "  change fullchangeid  " in capsys.readouterr().out


@pytest.mark.parametrize("ordinary,held_count", [(True, 1), (False, 1), (False, 0)])
def test_v55_output_includes_sent_back_rows_and_limits_text(team, capsys, ordinary, held_count):
    if ordinary:
        finding(team)
    rows = [dict(change_id="alpha", commit_id="1234567890abcdef", zone="app", where="new.py:2",
                 severity=1, what="x" * 110, time="earlier")] * held_count
    team.ports.sent_back_open = Mock(return_value=rows)
    for as_json in (True, False):
        cmd_findings(team, args(open=True, zone="app", json=as_json), ports=team.ports)
        team.ports.sent_back_open.assert_called_with(team, "app")
        text = capsys.readouterr().out
        if as_json:
            result = json.loads(text)
            assert result["sent_back"] == rows and len(result["findings"]) == int(ordinary)
        else:
            line = "feature#1  open  sev 2 bug  zone app  wos wo1  by reviewer+peer  old.py:1: old problem\n"
            held_line = "sent-back alpha at 1234567890ab  sev 1  zone app  new.py:2: " + "x" * 100 + "\n"
            assert text == (line * ordinary + held_line * held_count or "no findings\n")


@pytest.mark.parametrize("command", ["show", "findings"])
def test_enabled_landing_ignores_v55_false(command, capsys):
    ports = memory()
    home = ports.files.home
    ports.files.ensure_folder(home)
    ports.files.write_text(home / "m.toml", 'repo = "~/repo"\nworktree_root = "~/worktrees"\n[land]\nenabled = true\nv55 = false\n')
    team = team_type(ports)("~/m.toml")
    if command == "show":
        ports.history = SimpleNamespace(resolve_revision=Mock(return_value=("fullchangeid123", "commit")),
                                        show=Mock(return_value="diff\n"))
        code = None
        try:
            cmd_show(ports, team, SimpleNamespace(change="full", since_approval=False))
        except SystemExit as exc:
            code = exc.code
        assert code is None
        assert capsys.readouterr().out == "diff\n"
    else:
        ports.files.ensure_folder(team.dir / "findings")
        ports.files.write_text(team.dir / PUBLISHED_FILE, '{"change_id": "fullchangeid123"}\n')
        ports.files.write_text(team.dir / "findings/full.json", "[]")
        ports.files.write_text(team.dir / "findings/fullchangeid123.json", '[{"id": "fullchangeid123#1"}]')
        cmd_findings(team, SimpleNamespace(feature="full", open=False, zone=None, json=True), ports=ports)
        assert json.loads(capsys.readouterr().out) == {
            "findings": [{"id": "fullchangeid123#1"}], "sent_back": []}


def test_show_refuses_a_manifest_without_enabled(capsys):
    ports = memory()
    home = ports.files.home
    ports.files.ensure_folder(home)
    ports.files.write_text(home / "m.toml", 'repo = "~/repo"\nworktree_root = "~/worktrees"\n[land]\nv55 = true\n')
    with pytest.raises(SystemExit) as refused:
        cmd_show(ports, team_type(ports)("~/m.toml"), SimpleNamespace(change="full", since_approval=False))
    assert refused.value.code == 5
    assert capsys.readouterr() == ("", "show needs [land] enabled = true\n")
