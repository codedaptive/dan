# codechi:test zut
from functools import partial
from pathlib import Path
from unittest.mock import patch

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.program.verb_access import handoff_readable, verb_access


def _access_setup(config, repo):
    files = FakeFiles("/scratch/catalog/products/sample", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    policy = Path("/scratch/catalog/products/sample/memory-access.toml")
    manifest = {
        "product": "sample",
        "assistants": [{"name": "seat", "agent": "spec-guard"},
                       {"name": "team", "agent": "repo-orchestrator"}],
        "lanes": [{"name": "shared"}, {"name": "design", "agent": "docs"}],
        "lane_agent": "spec-guard",
        "orc_agent": "spec-guard",
        "seats": {"orchestrator": "Orc-X"},
    }
    if config == "section-missing-narrowed":
        manifest["assistants"][0]["memory-access"] = {"repo": "read"}
    if config != "machine-missing":
        machine_text = {
            "section-missing-narrowed": '[memory.central]\nbackend = "moot"\nurl = "http://central.invalid:8242"\n',
            "section-missing": '[memory.central]\nbackend = "moot"\nurl = "http://central.invalid:8242"\n',
            "catalog-missing": '[memory.policy]\n',
        }.get(config, '[memory.policy]\ncatalog = "/scratch/catalog"\n')
        files.write_text(machine, machine_text)
    if config == "policy-directory":
        files.ensure_folder(policy)
    elif config != "policy-missing":
        policy_text = {
            "policy-bad-toml": '[memory-access.spec-guard\n',
            "policy-no-table": 'other = "value"\n',
        }.get(config, f'[memory-access.spec-guard]\nrepo = "{repo}"\ncentral = "none"\nhandoff = "own"\n'
                      '[memory-access.docs]\nrepo = "none"\ncentral = "none"\nhandoff = "none"\n'
                      '[memory-access.repo-orchestrator]\nrepo = "read-write"\ncentral = "read-write"\n'
                      'handoff = "team"\n')
        files.write_text(policy, policy_text)
    return files, machine, manifest


@pytest.mark.parametrize("caller,seat,scope,kind,action,repo,config,tokens,bound,target", [
    pytest.param("sample", "seat", "repo", "decision", "read-write", "read-write", "valid", None, False, None,
                 id="decision-repo-write"),
    pytest.param("other", "seat", "repo", "decision", "read-write", "read-write", "valid",
                 ("CODETEAM_TEAM=other is not team sample of /scratch/team.toml",), False, None, id="other-team"),
    pytest.param(None, "seat", "repo", "decision", "read-write", "read-write", "valid",
                 ("CODETEAM_TEAM is unset or empty: /scratch/team.toml is team sample",), False, None, id="team-unset"),
    pytest.param("", "seat", "repo", "decision", "read-write", "read-write", "valid",
                 ("CODETEAM_TEAM is unset or empty: /scratch/team.toml is team sample",), False, None, id="team-empty"),
    pytest.param("sample", "seat", "repo", "questions", "read", "read", "valid", None, False, None,
                 id="questions-list-read"),
    pytest.param("sample", "seat", "repo", "questions", "read", "read-write", "valid", None, False, None,
                 id="questions-list-write-grant"),
    pytest.param("sample", "seat", "repo", "questions", "read-write", "read-write", "valid", None, True, None,
                 id="questions-ask-write-partial"),
    pytest.param("sample", "seat", "repo", "questions", "read-write", "read", "valid",
                 ("/scratch/catalog/products/sample/memory-access.toml", "[memory-access.spec-guard]"), False, None,
                 id="questions-write-refused"),
    pytest.param("sample", "seat", "central", "questions", "read", "read-write", "valid",
                 ("for questions in central", "[memory-access.spec-guard]", "grants none"), False, None,
                 id="questions-central-refused"),
    pytest.param("sample", "seat", "central", "decision", "read", "read-write", "valid",
                 ("/scratch/catalog/products/sample/memory-access.toml", "[memory-access.spec-guard]"), False, None,
                 id="decision-central-refused"),
    pytest.param("sample", "seat", "repo", "decision", "delete", "read-write", "valid", ("unknown action", "delete"), False, None,
                 id="unknown-action"),
    pytest.param("sample", "seat", "repo", "decision", "read", "read-write", "machine-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="machine-missing"),
    pytest.param("sample", "seat", "repo", "decision", "read", "read-write", "section-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="policy-section-missing"),
    pytest.param("sample", "seat", "repo", "decision", "read", "read-write", "catalog-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="catalog-missing"),
    pytest.param("sample", "seat", "repo", "decision", "read", "read-write", "policy-missing",
                 ("/scratch/catalog/products/sample/memory-access.toml", "missing"), False, None, id="policy-missing"),
    pytest.param("sample", "seat", "repo", "decision", "read", "read-write", "policy-directory",
                 ("/scratch/catalog/products/sample/memory-access.toml", "unreadable"), False, None,
                 id="policy-unreadable"),
    pytest.param("sample", "seat", "repo", "decision", "read", "read-write", "policy-bad-toml",
                 ("/scratch/catalog/products/sample/memory-access.toml", "malformed"), False, None,
                 id="policy-bad-toml"),
    pytest.param("sample", "seat", "repo", "decision", "read", "read-write", "policy-no-table",
                 ("/scratch/catalog/products/sample/memory-access.toml", "malformed"), False, None,
                 id="policy-no-table"),
    pytest.param("sample", None, "repo", "decision", "read", "read-write", "valid", ("CODETEAM_SESSION",), False, None,
                 id="seat-unset"),
    pytest.param("sample", "", "repo", "decision", "read", "read-write", "valid", ("CODETEAM_SESSION",), False, None,
                 id="seat-empty"),
    pytest.param("sample", "unknown", "repo", "decision", "read", "read-write", "valid",
                 ("CODETEAM_SESSION", "unknown", "[[assistants]]", "/scratch/team.toml"), False, None,
                 id="seat-unknown"),
    pytest.param("sample", "Orc-X", "repo", "decision", "read", "read-write", "valid",
                 ("CODETEAM_SESSION", "Orc-X", "[[assistants]]", "/scratch/team.toml"), False, None,
                 id="display-alias-not-seat"),
    pytest.param("sample", "shared", "repo", "decision", "read-write", "read-write", "valid", None, False, None,
                 id="lane-default-agent"),
    pytest.param("sample", "design", "repo", "decision", "read", "read-write", "valid", ("[memory-access.docs]",), False, None,
                 id="lane-explicit-agent"),
    pytest.param("sample", "orc", "repo", "decision", "read-write", "read-write", "valid", None, False, None,
                 id="orc-agent"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "section-missing", None, False, None,
                 id="no-policy-own-read"),
    pytest.param("sample", "seat", "repo", "handoff", "read-write", "read-write", "section-missing", None, False, None,
                 id="no-policy-own-write"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "policy-missing", None, False, "seat",
                 id="no-policy-own-target-read"),
    pytest.param("sample", "seat", "repo", "handoff", "read-write", "read-write", "policy-missing", None, False, "seat",
                 id="no-policy-own-target-write"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "machine-missing", None, False, None,
                 id="no-machine-own-read"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "catalog-missing", None, False, None,
                 id="no-catalog-own-read"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "policy-directory", None, False, None,
                 id="unreadable-policy-own-read"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "policy-bad-toml", None, False, None,
                 id="malformed-policy-own-read"),
    pytest.param("sample", "design", "repo", "handoff", "read", "read-write", "section-missing", None, False, None,
                 id="no-policy-design-own-read"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "section-missing-narrowed", None, False, None,
                 id="no-policy-narrowed-own-read"),
    pytest.param("sample", "seat", "repo", "questions", "read", "read-write", "section-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="no-policy-questions-refused"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "section-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, "shared", id="no-policy-other-target-refused"),
    pytest.param("sample", "seat", "repo", "handoff", "delete", "read-write", "section-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="no-policy-delete-refused"),
    pytest.param("sample", "unknown", "repo", "handoff", "read", "read-write", "section-missing",
                 ("CODETEAM_SESSION", "unknown", "[[assistants]]", "/scratch/team.toml"), False, None,
                 id="no-policy-unknown-seat-refused"),
    pytest.param("other", "seat", "repo", "handoff", "read", "read-write", "section-missing",
                 ("CODETEAM_TEAM=other is not team sample of /scratch/team.toml",), False, None,
                 id="no-policy-other-team-refused"),
    pytest.param("sample", None, "repo", "handoff", "read", "read-write", "section-missing",
                 ("CODETEAM_SESSION is unset or empty",), False, None, id="no-policy-unset-seat-refused"),
    pytest.param("sample", "seat", "central", "handoff", "read", "read-write", "section-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="no-policy-central-handoff-refused"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "valid", None, False, None, id="own-self"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, "shared",
                 id="own-other"),
    pytest.param("sample", "team", "repo", "handoff", "read", "read-write", "valid", None, False, None, id="team-self"),
    pytest.param("sample", "team", "repo", "handoff", "read", "read-write", "valid", None, False, "seat", id="team-other"),
    pytest.param("sample", "design", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, None,
                 id="none-self"),
    pytest.param("sample", "design", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, "seat",
                 id="none-other"),
    pytest.param("sample", "seat", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, "ghost",
                 id="own-unknown-target-grant-refusal"),
    pytest.param("sample", "design", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, "ghost",
                 id="none-unknown-target-grant-refusal"),
    pytest.param("sample", "team", "repo", "handoff", "read", "read-write", "valid", ("ghost", "is not a seat", "/scratch/team.toml"),
                 False, "ghost", id="unknown-target"),
])
def test_verb_access(caller, seat, scope, kind, action, repo, config, tokens, bound, target):
    files, machine, manifest = _access_setup(config, repo)
    environ = {} if seat is None else {"CODETEAM_SESSION": seat}
    if caller is not None:
        environ["CODETEAM_TEAM"] = caller
    with patch.object(files, "read_text", wraps=files.read_text) as read_text, \
            patch.object(files, "read_bytes", wraps=files.read_bytes) as read_bytes:
        if bound:
            check = partial(verb_access, manifest, environ, machine_toml=machine,
                            manifest_path=Path("/scratch/team.toml"), files=files)
            result = check(scope, kind, action, target=target)
        else:
            result = verb_access(manifest, environ, scope, kind, action, machine_toml=machine,
                                 manifest_path=Path("/scratch/team.toml"), files=files, target=target)
        if seat is None or seat == "":
            read_text.assert_not_called()
            read_bytes.assert_not_called()
    if tokens is None:
        assert result is None
    else:
        assert isinstance(result, str) and result
        for token in tokens:
            assert token in result
        if "grants none" in tokens:
            assert "is not a seat" not in result


@pytest.mark.parametrize("seats", [
    pytest.param({"orchestrator": "Orc-Y", "coordinator": "Coord-X"}, id="seats-renamed"),
    pytest.param(None, id="seats-removed"),
])
def test_verb_access_reads_no_alias(seats):
    files, machine, manifest = _access_setup("valid", "read-write")
    changed = dict(manifest)
    if seats is None:
        del changed["seats"]
    else:
        changed["seats"] = seats
    queries = [
        ("repo", "decision", "read-write", None),
        ("central", "decision", "read", None),
        ("repo", "handoff", "read", None),
        ("repo", "handoff", "read", "seat"),
    ]
    non_seats = ("Orc-X", "Orc-Y", "spec-guard", "repo-orchestrator", "docs")
    for seat in ("orc", "seat", "team", "shared", "design", *non_seats):
        for scope, kind, action, target in queries:
            answers = [verb_access(current, {"CODETEAM_SESSION": seat, "CODETEAM_TEAM": "sample"},
                                   scope, kind, action,
                                   machine_toml=machine, manifest_path=Path("/scratch/team.toml"),
                                   files=files, target=target)
                       for current in (manifest, changed)]
            assert answers[0] == answers[1]
            if seat in non_seats:
                assert all(isinstance(answer, str) and answer for answer in answers)
            if seat == "orc" and (scope, kind, action) == ("repo", "decision", "read-write"):
                assert answers == [None, None]


@pytest.mark.parametrize("policy,seat,environ,tokens", [
    pytest.param(False, "seat", {"CODETEAM_TEAM": "sample"}, None, id="no-policy-readable"),
    pytest.param(True, "seat", {"CODETEAM_TEAM": "sample"}, None, id="policy-own-readable"),
    pytest.param(False, "", {"CODETEAM_TEAM": "sample"}, ("CODETEAM_SESSION is unset or empty",), id="empty-seat"),
    pytest.param(False, "unknown", {"CODETEAM_TEAM": "sample"},
                 ("unknown", "[[assistants]]", "/scratch/team.toml"), id="unknown-seat"),
    pytest.param(False, "seat", {"CODETEAM_TEAM": "other"},
                 ("CODETEAM_TEAM=other is not team sample of /scratch/team.toml",), id="other-team"),
    pytest.param(True, "design", {"CODETEAM_TEAM": "sample"}, ("grants none",), id="policy-none"),
    pytest.param(True, "seat", {"CODETEAM_TEAM": "sample", "CODETEAM_SESSION": "design"}, None,
                 id="seat-overrides-environ"),
])
def test_handoff_readable(policy, seat, environ, tokens):
    files = FakeFiles("/scratch/catalog/products/sample", clock=FakeClock())
    machine = Path("/scratch/machine.toml")
    manifest_path = Path("/scratch/team.toml")
    manifest = {
        "product": "sample",
        "assistants": [{"name": "seat", "agent": "spec-guard"}],
        "lanes": [{"name": "design", "agent": "docs"}],
    }
    if policy:
        files.write_text(machine, '[memory.policy]\ncatalog = "/scratch/catalog"\n')
        files.write_text(
            Path("/scratch/catalog/products/sample/memory-access.toml"),
            '[memory-access.spec-guard]\nrepo = "read-write"\ncentral = "none"\nhandoff = "own"\n'
            '[memory-access.docs]\nrepo = "none"\ncentral = "none"\nhandoff = "none"\n',
        )
    else:
        files.write_text(machine, '[memory.central]\nbackend = "moot"\n')
    result = handoff_readable(manifest, seat, environ=environ, machine_toml=machine,
                              manifest_path=manifest_path, files=files)
    if tokens is None:
        assert result is None
    else:
        assert isinstance(result, str) and result
        for token in tokens:
            assert token in result
