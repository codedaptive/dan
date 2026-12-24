# codechi:test zut
from functools import partial
from pathlib import Path
from unittest.mock import patch

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.program.verb_access import verb_access


@pytest.mark.parametrize("seat,scope,kind,action,repo,config,tokens,bound,target", [
    pytest.param("seat", "repo", "decision", "read-write", "read-write", "valid", None, False, None,
                 id="decision-repo-write"),
    pytest.param("seat", "repo", "questions", "read", "read", "valid", None, False, None,
                 id="questions-list-read"),
    pytest.param("seat", "repo", "questions", "read", "read-write", "valid", None, False, None,
                 id="questions-list-write-grant"),
    pytest.param("seat", "repo", "questions", "read-write", "read-write", "valid", None, True, None,
                 id="questions-ask-write-partial"),
    pytest.param("seat", "repo", "questions", "read-write", "read", "valid",
                 ("/scratch/catalog/products/sample/memory-access.toml", "[memory-access.spec-guard]"), False, None,
                 id="questions-write-refused"),
    pytest.param("seat", "central", "questions", "read", "read-write", "valid",
                 ("for questions in central", "[memory-access.spec-guard]", "grants none"), False, None,
                 id="questions-central-refused"),
    pytest.param("seat", "central", "decision", "read", "read-write", "valid",
                 ("/scratch/catalog/products/sample/memory-access.toml", "[memory-access.spec-guard]"), False, None,
                 id="decision-central-refused"),
    pytest.param("seat", "repo", "decision", "delete", "read-write", "valid", ("unknown action", "delete"), False, None,
                 id="unknown-action"),
    pytest.param("seat", "repo", "decision", "read", "read-write", "machine-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="machine-missing"),
    pytest.param("seat", "repo", "decision", "read", "read-write", "section-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="policy-section-missing"),
    pytest.param("seat", "repo", "decision", "read", "read-write", "catalog-missing",
                 ("/scratch/machine.toml", "[memory.policy]"), False, None, id="catalog-missing"),
    pytest.param("seat", "repo", "decision", "read", "read-write", "policy-missing",
                 ("/scratch/catalog/products/sample/memory-access.toml", "missing"), False, None, id="policy-missing"),
    pytest.param("seat", "repo", "decision", "read", "read-write", "policy-directory",
                 ("/scratch/catalog/products/sample/memory-access.toml", "unreadable"), False, None,
                 id="policy-unreadable"),
    pytest.param("seat", "repo", "decision", "read", "read-write", "policy-bad-toml",
                 ("/scratch/catalog/products/sample/memory-access.toml", "malformed"), False, None,
                 id="policy-bad-toml"),
    pytest.param("seat", "repo", "decision", "read", "read-write", "policy-no-table",
                 ("/scratch/catalog/products/sample/memory-access.toml", "malformed"), False, None,
                 id="policy-no-table"),
    pytest.param(None, "repo", "decision", "read", "read-write", "valid", ("CODETEAM_SESSION",), False, None,
                 id="seat-unset"),
    pytest.param("", "repo", "decision", "read", "read-write", "valid", ("CODETEAM_SESSION",), False, None,
                 id="seat-empty"),
    pytest.param("unknown", "repo", "decision", "read", "read-write", "valid",
                 ("CODETEAM_SESSION", "unknown", "[[assistants]]", "/scratch/team.toml"), False, None,
                 id="seat-unknown"),
    pytest.param("Orc-X", "repo", "decision", "read", "read-write", "valid",
                 ("CODETEAM_SESSION", "Orc-X", "[[assistants]]", "/scratch/team.toml"), False, None,
                 id="display-alias-not-seat"),
    pytest.param("shared", "repo", "decision", "read-write", "read-write", "valid", None, False, None,
                 id="lane-default-agent"),
    pytest.param("design", "repo", "decision", "read", "read-write", "valid", ("[memory-access.docs]",), False, None,
                 id="lane-explicit-agent"),
    pytest.param("orc", "repo", "decision", "read-write", "read-write", "valid", None, False, None,
                 id="orc-agent"),
    pytest.param("seat", "repo", "handoff", "read", "read-write", "valid", None, False, None, id="own-self"),
    pytest.param("seat", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, "shared",
                 id="own-other"),
    pytest.param("team", "repo", "handoff", "read", "read-write", "valid", None, False, None, id="team-self"),
    pytest.param("team", "repo", "handoff", "read", "read-write", "valid", None, False, "seat", id="team-other"),
    pytest.param("design", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, None,
                 id="none-self"),
    pytest.param("design", "repo", "handoff", "read", "read-write", "valid", ("grants none",), False, "seat",
                 id="none-other"),
    pytest.param("team", "repo", "handoff", "read", "read-write", "valid", ("ghost", "/scratch/team.toml"),
                 False, "ghost", id="unknown-target"),
])
def test_verb_access(seat, scope, kind, action, repo, config, tokens, bound, target):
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
    if config != "machine-missing":
        machine_text = {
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
    environ = {} if seat is None else {"CODETEAM_SESSION": seat}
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
