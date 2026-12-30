# codechi:test zit
import hashlib
import json
import shlex
from pathlib import Path

from codeteam2.program import loop_session, open_runtime, open_team
from dan.fakes.terminals import FakeTerminals
from dan.testing.scheduler_fake_herdr_app import fake_herdr_app
from dan.testing.scheduler_panes import FakeHerdr


def test_runtime_start_persists_codex_turn_source(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    monkeypatch.setenv("PROXY_KEY", "process-value")
    repo = tmp_path / "repo"
    repo.mkdir()
    root = tmp_path / "team"
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "launch-test"\nrepo = {json.dumps(str(repo))}\n'
        f'worktree_root = {json.dumps(str(root))}\n'
        'repo_name = "scratch"\nbase = "main"\nmodel = "claude-opus-5-5"\n'
        'harness = "codex"\ncodex_model = "gpt-5.4"\neffort = "high"\n'
        '[[assistants]]\nname = "writer"\ntier = "design"\neffort = "high"\n'
        '[v2]\nmcp = false\n'
    )
    config = tmp_path / ".codeteam"
    config.mkdir()
    binary = tmp_path / "installed" / "codex"
    (config / "install.toml").write_text(
        '[harness]\ncodex = true\n'
        f'[codex]\npath = {json.dumps(str(binary))}\nversion = "1.2"\n'
        '[codex.hooks_sha256]\nlaunch-test = "0cbcae5314557c56e57b28e180f747b18ed858897d7489bcfc7e7ab3c58c6ac6"\n'
    )
    policy = ('model_provider = "proxy"\n[model_providers.proxy]\n'
              'base_url = "http://proxy.invalid/v1"\nwire_api = "responses"\nenv_key = "PROXY_KEY"\n')
    (config / "codex-launch-policy.toml").write_text(policy)
    loop_session.cache_clear()
    try:
        team = open_team(manifest)
        team.ports.seats.session.team_file.write_text('{"lanes": {}}')
        home = team.home / "codex-home"
        profiles = home / "profiles"
        profiles.mkdir(parents=True)
        (home / "config.toml").write_text(policy)
        hooks = home / "plugins/cache/ccdan@dan-launch-test/1.10.0/hooks/hooks.json"
        hooks.parent.mkdir(parents=True)
        hooks.write_bytes(b'{"hooks": {}}')
        profile = ('model_reasoning_effort = "high"\ndeveloper_instructions = "seat text"\n'
                   '[plugins."ccdan@dan-launch-test"]\nenabled = true\n')
        digest = hashlib.sha256(profile.encode()).hexdigest()
        snapshot = profiles / f"dan-launch-test-writer-{digest}.toml"
        snapshot.write_text(profile)
        seat = team.session("writer")
        terminals = FakeTerminals()
        logs = []
        runtime = open_runtime(team, log=logs.append, herdr=FakeHerdr({}), terminals=terminals,
                               herdr_app=fake_herdr_app(team))
        try:
            assert runtime.start(seat, team.load_state()) is True, "\n".join(logs)
            record = team.load_state()["writer"]
            assert record.get("harness") == "codex"
            session_dir = root / "design" / "writer"
            assert record.get("session_dir") == str(session_dir)
            terminal = terminals.get(record["address"])
            assert terminal.argv == ("bash", str(team.dir / "launch" / "writer.sh"))
            script = (team.dir / "launch" / "writer.sh").read_text()
            argv = shlex.split(next(line for line in script.splitlines() if line.startswith("exec ")))
            assert argv[:7] == ["exec", str(binary), "--no-daemon", "-C", str(repo), "-p", f"dan-launch-test-writer-{digest}"]
            exports = dict(shlex.split(line[7:])[0].split("=", 1)
                           for line in script.split("\nexec ", 1)[0].splitlines()
                           if line.startswith("export ") and "=" in line)
            assert exports.get("CODETEAM_SESSION") == "writer"
            assert str(Path(__file__).resolve().parents[3] / "lib") in exports.get("PYTHONPATH", "").split(":")

            session_dir.mkdir(parents=True, exist_ok=True)
            rollout = tmp_path / "rollout.jsonl"
            (session_dir / ".thread.json").write_text(json.dumps({"thread_id": "thread-a", "rollout": str(rollout)}))
            rollout.write_text(json.dumps({"type": "event_msg", "timestamp": "1970-01-01T00:00:21Z",
                                           "payload": {"type": "task_complete", "last_agent_message": "done"}}) + "\n")
            source = runtime.transcript(record)
            assert source is not None
            assert source.rollout == str(rollout)
            assert source.turn(runtime.files).turn_end_at == 21.0
        finally:
            runtime.store.close()
    finally:
        loop_session.cache_clear()
