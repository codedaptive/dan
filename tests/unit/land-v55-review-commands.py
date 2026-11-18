"""Review command parsing, dispatch and findings presentation."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_review_commands", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_convention_is_a_finding_kind():
    assert "convention" in cl.FINDING_KINDS


@pytest.mark.parametrize(("command", "name", "attribute", "expected"), [
    (["squash", "z", "--fixes", "a", "--fixes", "b", "-m", "m"], "cmd_squash", "fixes", ["a", "b"]),
    (["layers", "--change", "X"], "cmd_layers", "change", "X"),
    (["finding", "X", "--zone", "z"], "cmd_finding", "feature", "X"),
])
def test_parser_dispatches_new_arguments(monkeypatch, command, name, attribute, expected):
    team = object()
    handler = Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, name, handler)
    cl.main(["manifest.toml", *command])
    assert handler.call_args.args[0] is team
    assert getattr(handler.call_args.args[1], attribute) == expected


def test_findings_resolves_prefix(monkeypatch, capsys):
    team = SimpleNamespace(v55=True)
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchangeid123"}), raising=False)
    load = Mock(return_value=[])
    monkeypatch.setattr(cl, "load_findings", load)
    cl.cmd_findings(team, SimpleNamespace(feature="full", open=False, zone=None, json=False))
    load.assert_called_once_with(team, "fullchangeid123")


def test_findings_unknown_key_is_used_as_given(monkeypatch):
    team = SimpleNamespace(v55=True)
    monkeypatch.setattr(cl, "published_change", Mock(return_value=None), raising=False)
    load = Mock(return_value=[])
    monkeypatch.setattr(cl, "load_findings", load)
    cl.cmd_findings(team, SimpleNamespace(feature="validation", open=False, zone=None, json=False))
    load.assert_called_once_with(team, "validation")


def test_findings_text_names_change(monkeypatch, capsys):
    team = SimpleNamespace(v55=True)
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchangeid123"}), raising=False)
    monkeypatch.setattr(cl, "load_findings", lambda team, key: [{"id": "fullchangeid123#1", "change_id": "fullchangeid123", "state": "open", "severity": 2, "kind": "spec", "zone": "z", "wos": [], "by": "A", "also": [], "where": "a.py:1", "what": "broken"}])
    cl.cmd_findings(team, SimpleNamespace(feature="full", open=False, zone=None, json=False))
    assert "  change fullchangeid  " in capsys.readouterr().out


def test_layers_json_rev_parses_commit_not_label(monkeypatch, capsys):
    team = SimpleNamespace(v55=True, landing="main", repo=Path("repo"), manifest="team.toml")
    def unexpected_layers(*args):
        pytest.fail("--change must not call layer_violations directly")

    monkeypatch.setattr(cl, "layer_violations", unexpected_layers)
    monkeypatch.setattr(cl, "change_layer_changes", Mock(return_value=(["a", "b"], "commit123", "commit123 (new since parent)", [])), raising=False)
    out = Mock(return_value="resolvedcommit")
    monkeypatch.setattr(cl, "out", out)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_layers(team, SimpleNamespace(ref=None, feature=None, change="full", json=True))
    assert exc.value.code == 0
    out.assert_called_once_with(team.repo, "rev-parse", "commit123")
    assert json.loads(capsys.readouterr().out)["ref"] == "resolvedcommit"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
