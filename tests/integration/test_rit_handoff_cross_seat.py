# codechi:test rit
import json
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest


def test_rit_handoff_main_shared_verb_access_cross_seat(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    from dan.contracts.validation.bound_net import BoundNet
    from dan.contracts.validation.scratch_env import scratch_env
    from dan.contracts.validation.scratch_moot import scratch_moot
    from dan.model.handoff import Handoff

    for key in tuple(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_", "MOOT", "XDG_")) or "ESTATE" in key:
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CODETEAM_TEAM", "cross-seat-rit")
    home = tmp_path / "home"
    home.mkdir()
    for key, value in scratch_env(tmp_path).items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("CODETEAM_HOME", str(Path(__file__).resolve().parents[2]))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(home / ".claude.json"))
    monkeypatch.chdir(tmp_path)

    import codeteam2.program as program
    import dan.program.team_memory as memory_program
    from codeteam2.cli import main

    monkeypatch.setattr(program, "open_runtime", lambda *args, **kwargs: SimpleNamespace())
    policy = tmp_path / "catalog" / "products" / "cross-seat-rit" / "memory-access.toml"
    policy.parent.mkdir(parents=True)
    policy.write_text(
        '[memory-access.repo-designer]\nrepo = "read-write"\ncentral = "none"\nhandoff = "team"\n'
        '[memory-access.spec-guard]\nrepo = "read-write"\ncentral = "none"\nhandoff = "own"\n',
    )
    machine = home / ".codeteam" / "machine.toml"
    machine.parent.mkdir()
    machine.write_text(f'[memory.policy]\ncatalog = {json.dumps(str(tmp_path / "catalog"))}\n')
    repo = tmp_path / "repo"
    repo.mkdir()
    scratch = tmp_path / "moot"
    scratch.mkdir()
    manifest = tmp_path / "team.toml"
    program.loop_session.cache_clear()
    try:
        with scratch_moot(scratch) as server:
            assert urlsplit(server.url).hostname == "127.0.0.1"
            assert urlsplit(server.url).port != 4242
            assert os.environ["CFFIXED_USER_HOME"] == str(home)
            monkeypatch.setattr(memory_program, "HttpNet", lambda: BoundNet(server))
            manifest.write_text(
                'product = "cross-seat-rit"\nbase = "main"\nrepo_name = "fixture"\n'
                f'repo = {json.dumps(str(repo))}\n'
                f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                '[[assistants]]\nname = "team-reader"\nagent = "repo-designer"\ntier = "design"\n'
                '[[assistants]]\nname = "own-reader"\nagent = "spec-guard"\ntier = "design"\n'
                '[[assistants]]\nname = "target"\nagent = "spec-guard"\ntier = "design"\n'
                '[memory]\nbackend = "moot"\n'
                f'repo_url = {json.dumps(server.url)}\n',
            )
            team = program.open_team(str(manifest))
            team.ports.seats.session.team_file.write_text(json.dumps({"lanes": {}}))
            team.memory.write_handoff(Handoff("target", "2026-01-01T00:00:00Z", "Target handoff"))
            capsys.readouterr()

            monkeypatch.setenv("CODETEAM_SESSION", "team-reader")
            assert main(["handoff", str(manifest), "--read", "target"]) is None
            assert capsys.readouterr().out == "Target handoff\n"

            monkeypatch.setenv("CODETEAM_SESSION", "own-reader")
            with pytest.raises(SystemExit) as refused:
                main(["handoff", str(manifest), "--read", "target"])
            assert str(refused.value) == (
                "codeteam2 handoff: own-reader (spec-guard) cannot use read for handoff in repo: "
                f"[memory-access.spec-guard] in {policy} grants none; nothing was read or written."
            )
            assert capsys.readouterr().out == ""
    finally:
        program.loop_session.cache_clear()
