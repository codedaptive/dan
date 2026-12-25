# codechi:test rit
import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.files import LocalFiles
from dan.program.zone_rules import ZoneRules
from dan.zone.enqueue import enqueue


@pytest.mark.parametrize("env,config,prior_dropped,expected_env,expected_dropped", [
    pytest.param(
        {"AA_TOKEN": "enqueue-private-token", "ZZ_PASSWORD": "enqueue-private-password",
         "PATH": "/bin", "SSH_AUTH_SOCK": "socket", "GIT_AUTHOR_NAME": "author"},
        "", [], {"PATH": "/bin", "SSH_AUTH_SOCK": "socket", "GIT_AUTHOR_NAME": "author"},
        ["AA_TOKEN", "ZZ_PASSWORD"], id="built-in-secret-names",
    ),
    pytest.param(
        {"AA_TOKEN": "enqueue-built-in-secret", "X_BEARER": "enqueue-configured-secret", "PATH": "/bin"},
        '[job_env]\ndrop_parts = [" BEARER "]\n', [], {"PATH": "/bin"},
        ["AA_TOKEN", "X_BEARER"], id="configured-pattern-through-enqueue",
    ),
    pytest.param(
        {"AA_TOKEN": "enqueue-new-secret", "PATH": "/bin"},
        "", ["ZZ_PASSWORD", "AA_TOKEN"], {"PATH": "/bin"},
        ["AA_TOKEN", "ZZ_PASSWORD"], id="existing-dropped-names-preserved",
    ),
])
def test_rit_zone_enqueue_uses_buildq_store_job(
    tmp_path: Path, env: dict[str, str], config: str, prior_dropped: list[str],
    expected_env: dict[str, str], expected_dropped: list[str],
) -> None:
    files = LocalFiles()
    ports = SimpleNamespace(
        files=files, rules=ZoneRules(files), env={}, cwd=tmp_path,
        expand=lambda value: Path(value).expanduser(),
    )
    if config:
        (tmp_path / "queue.toml").write_text(config, encoding="utf-8")
    queue = tmp_path / "queue"
    job = {
        "ticket": "zone-enqueue-store-job", "kind": "run", "state": "queued", "class": "full",
        "key": "enqueue-store-job", "worktree": str(tmp_path), "command": ["test-command"],
        "test_flags": [], "env": env, "env_dropped": prior_dropped,
    }
    original = deepcopy(job)

    ticket, created = enqueue(queue, job, single=False, ports=ports)

    assert (ticket, created) == ("zone-enqueue-store-job", True)
    raw = (queue / "zone-enqueue-store-job.json").read_bytes()
    saved = json.loads(raw)
    assert saved == {**original, "env": expected_env, "env_dropped": expected_dropped}
    for name in expected_dropped:
        if name in env:
            assert env[name].encode("utf-8") not in raw
    assert job == original
