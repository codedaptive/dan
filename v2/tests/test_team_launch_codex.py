# codechi:test zut
import json
import shlex
from unittest.mock import Mock

import pytest

from dan.model.model_refused import ModelRefused
from dan.team.team import Team
from dan.team.team_thread_record import thread_record


@pytest.mark.parametrize("case,backend,delivery_id", [
    ("fresh", "files", None), ("fresh", "moot", None), ("fresh-no-start", "files", None),
    ("resume", "files", None), ("resume", "moot", None),
    ("seat-resume", "files", None), ("refused", "files", None), ("missing-model", "files", None),
    ("claude-override", "files", None),
    ("fresh", "files", "recovery-123"), ("resume", "files", "recovery-123"),
    ("seat-resume", "files", "recovery-123"), ("claude-seat-resume", "files", "recovery-123"),
])
def test_write_launch_script_codex(tmp_path, team_inputs, case, backend, delivery_id):
    team = Team(*team_inputs(
        tmp_path, env={"HOME": str(tmp_path), "CODEX_HOME": str(tmp_path / "outside-process")},
        manifest={"harness": "codex", "effort": "high", "memory": {"backend": backend},
                  **({} if case == "missing-model" else {"codex_model": "gpt-5.4"})},
        assistants={"writer": {"harness": "claude"}},
        cfg={"session_env": {"orc": {"CODETEAM_START_ID": "configured", "CODEX_HOME": "/outside-config"},
                             "writer": {"CODETEAM_START_ID": "configured"}}},
        record={"exists": True, "harness": {"codex": True, "claude_code": True}},
    ))
    files = team.ports.files
    seats = team.ports.seats
    seats.codex_bin = str(tmp_path / "installed" / "codex")
    profile_stem = "dan-test-orc-0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    snapshot = str(team.home / "codex-home" / "profiles" / f"{profile_stem}.toml")
    seats.snapshot = Mock(return_value=snapshot)
    seats.policy = str(tmp_path / "host-policy.toml")
    seats.team_config = str(tmp_path / "team-config.toml")
    refusal = ModelRefused("launch refused", model="gpt-5.4", source="profile")
    seats.check_codex_launch = Mock(side_effect=refusal if case == "refused" else None)
    key = "writer" if case in ("claude-override", "claude-seat-resume") else "orc"
    if case == "claude-seat-resume":
        team.ports.clock.new_sid = Mock(return_value="00000000-0000-4000-8000-000000000001")
    seat = team.session(key)
    target = seats.launch_target(team.team_json(), key)
    if case == "resume":
        files.ensure_folder(target.session_dir)
        files.write_text(target.session_dir / ".thread.json", json.dumps({
            "thread_id": "thread-123", "rollout": str(tmp_path / "rollout.jsonl")
        }))
    script = team.dir / "launch" / f"{key}.sh"
    if case in ("refused", "missing-model"):
        with pytest.raises(ModelRefused) as error:
            team.write_launch_script(seat, mail="private mail")
        assert not files.exists(script)
        if case == "missing-model":
            assert "codex_model" in str(error.value)
            seats.check_codex_launch.assert_not_called()
        return

    binding = {}
    first_prompt = f"/seat-resume {key}" if case in ("seat-resume", "claude-seat-resume") else None
    path, _ = team.write_launch_script(
        seat, mail="private mail", first_prompt=first_prompt,
        **({} if case == "fresh-no-start" else {"start_id": "start-123"}),
        **({"binding": binding} if case in ("fresh", "resume") or delivery_id else {}),
        **({"delivery_id": delivery_id} if delivery_id else {}),
    )
    assert path == script
    text = files.read_text(path)
    assert "export CODETEAM_START_ID=configured\n" in text
    if case == "fresh-no-start":
        assert "export CODETEAM_START_ID=start-123\n" not in text
    else:
        assert text.index("export CODETEAM_START_ID=configured\n") < text.index("export CODETEAM_START_ID=start-123\n")
        assert text.index("export CODETEAM_START_ID=start-123\n") < text.index("\nexec ")
    assert "CODETEAM_START_ID" not in team.ports.env
    argv = shlex.split(text[text.index("\nexec ") + 1:])
    if case in ("claude-override", "claude-seat-resume"):
        assert argv[1] == target.claude_bin
        for flag, value in [("--effort", "high"), ("--name", "writer"),
                            ("--append-system-prompt-file", str(team.home / "roles" / "writer.md"))]:
            assert argv[argv.index(flag) + 1] == value
        assert "--session-id" in argv
        seats.check_codex_launch.assert_not_called()
    else:
        seats.check_codex_launch.assert_called_once()
        assert seats.check_codex_launch.call_args.kwargs == {
            "snapshot": snapshot, "policy": seats.policy, "team_config": seats.team_config,
            "seat": "orc", "effort": "high",
        }
        seats.snapshot.assert_called_once_with("orc")
        assert snapshot.startswith("/")
        assert seats.check_codex_launch.call_args.args[1] == argv[1:-1]
        assert seats.check_codex_launch.call_args.args[2]["CODEX_HOME"] == str(team.home / "codex-home")
        exports = [line for line in text.splitlines() if line.startswith("export CODEX_HOME=")]
        assert exports == [f"export CODEX_HOME={shlex.quote(str(team.home / 'codex-home'))}"]
        assert argv[1] == seats.codex_bin
        assert "--no-daemon" in argv
        assert argv.count("-p") == 1
        assert argv.count("-m") == 1
        for flag, value in [("-C", str(tmp_path / "repo")), ("-p", profile_stem), ("-m", "gpt-5.4"),
                            ("-s", "danger-full-access"), ("-a", "never")]:
            assert argv[argv.index(flag) + 1] == value
        if case == "resume":
            assert argv[argv.index("resume") + 1] == "thread-123"
            assert binding == {"kind": "resume", "conversation_id": "thread-123",
                               **({"delivery_id": delivery_id} if delivery_id else {})}
        else:
            assert "resume" not in argv[2:-1]
            if case == "fresh" or delivery_id:
                assert binding == {"kind": "start", "conversation_id": None,
                                   **({"delivery_id": delivery_id} if delivery_id else {})}
    assert "private mail" not in text
    prompt = argv[-1]
    if delivery_id:
        assert prompt.count("[delivery recovery-123]") == 1
        baseline_binding = {}
        baseline, _ = team.write_launch_script(
            seat, mail="private mail", first_prompt=first_prompt, start_id="start-123", binding=baseline_binding,
        )
        baseline_text = files.read_text(baseline)
        baseline_argv = shlex.split(baseline_text[baseline_text.index("\nexec ") + 1:])
        assert argv[:-1] == baseline_argv[:-1]
        assert prompt.startswith(baseline_argv[-1])
        assert prompt[len(baseline_argv[-1]):].strip() == "[delivery recovery-123]"
        if case == "claude-seat-resume":
            assert baseline_argv[-1] == "/seat-resume writer"
            assert prompt == "/seat-resume writer [delivery recovery-123]"
            assert baseline_binding == {"kind": "start", "conversation_id": None}
            assert binding == {**baseline_binding, "delivery_id": "recovery-123"}
    else:
        assert "[delivery " not in prompt
    if case in ("seat-resume", "claude-seat-resume"):
        assert f"/seat-resume {key}" in prompt
        return
    assert "charter" in prompt.lower()
    assert f"handoff {team.manifest} --read" in prompt
    charter = prompt.lower().index("charter")
    handoff = prompt.index(f"handoff {team.manifest} --read")
    assert charter < handoff
    if backend == "moot":
        assert handoff < prompt.lower().index("journal")
        assert handoff < prompt.lower().index("memor")


@pytest.mark.parametrize("change,recovery,expected", [
    ({}, ("team", "orc", "start-123"), "record"),
    ({"team": "team"}, ("team", "orc", "start-123"), "record"),
    ({"team": "other"}, ("team", "orc", "start-123"), "reject"),
    ({"seat": "orc"}, ("team", "orc", "start-123"), "record"),
    ({"seat": "other"}, ("team", "orc", "start-123"), "reject"),
    ({"start_id": None}, ("team", "orc", "start-123"), "reject"),
    ({"start_id": "start-previous"}, ("team", "orc", "start-123"), "reject"),
    ({"thread_id": None}, ("team", "orc", "start-123"), "reject"),
    ({"thread_id": ""}, ("team", "orc", "start-123"), "reject"),
    ({"thread_id": "   "}, ("team", "orc", "start-123"), "reject"),
    (None, ("team", "orc", "start-123"), "missing"),
    ({"start_id": None}, None, "record"),
    ({"thread_id": "   "}, None, "record"),
    ({"thread_id": ""}, None, "error"),
    (None, None, "missing"),
], ids=["hook-shape", "matching-team", "wrong-team", "matching-seat", "wrong-seat",
        "missing-start", "different-resume", "missing-thread", "empty-thread", "blank-thread", "missing-record",
        "ordinary-record", "ordinary-whitespace-thread", "ordinary-empty-thread", "ordinary-missing-record"])
def test_thread_record(tmp_path, team_inputs, change, recovery, expected):
    files = team_inputs(tmp_path, env={"HOME": str(tmp_path)})[2].files
    session_dir = tmp_path / "session"
    record = {"harness": "codex", "source": "startup", "start_id": "start-123", "thread_id": "thread-123"}
    if change is not None:
        for key, value in change.items():
            if value is None:
                record.pop(key)
            else:
                record[key] = value
        files.ensure_folder(session_dir)
        files.write_text(session_dir / ".thread.json", json.dumps(record))
    kwargs = {} if recovery is None else {"recovery": recovery}
    try:
        result = thread_record(files, session_dir, **kwargs)
    except ValueError:
        assert expected in ("reject", "error")
    else:
        if expected == "record":
            assert result == record
        else:
            assert expected in ("reject", "missing")
            assert result is None


@pytest.mark.parametrize("harness,change,expected,source", [
    ("claude", {}, True, None),
    ("claude", {"source": "resume"}, True, None),
    ("claude", {"source": "compact"}, True, None),
    ("claude", {"team": "product-alpha", "seat": "orc"}, True, None),
    ("claude", {"team": "product-beta"}, False, None),
    ("claude", {"seat": "writer"}, False, None),
    ("claude", {"start_id": None}, False, None),
    ("claude", {"start_id": "start-old"}, False, None),
    ("claude", {"source": "other"}, False, None),
    ("claude", {"source": None}, False, None),
    ("claude", {"session_id": None}, False, None),
    ("claude", "malformed", False, None),
    ("claude", "missing", False, None),
    ("codex", {}, True, None),
    ("codex", {"team": "product-alpha"}, True, None),
    ("codex", {"team": "product-beta"}, False, None),
    ("codex", {"seat": "orc"}, True, None),
    ("codex", {"seat": "writer"}, False, None),
    ("codex", {"start_id": None}, False, None),
    ("codex", {"start_id": "start-old"}, False, None),
    ("codex", {"thread_id": None}, False, None),
    ("codex", {"thread_id": "   "}, False, None),
    ("codex", "malformed", False, None),
    ("codex", "missing", False, None),
    ("claude", {"source": "clear", "team": "product-alpha", "seat": "orc"}, True, "clear"),
    ("claude", {"source": "clear"}, False, "startup"),
    ("claude", {}, False, "clear"),
    ("claude", {"source": "clear", "team": "product-beta"}, False, "clear"),
    ("claude", {"source": "clear", "seat": "writer"}, False, "clear"),
    ("claude", {"source": "clear", "start_id": "start-old"}, False, "clear"),
    ("claude", {"source": "clear", "transcript_path": "relative.jsonl"}, False, "clear"),
    ("codex", {}, True, "clear"),
], ids=["claude-startup", "claude-resume", "claude-compact", "claude-matching-identities",
        "claude-foreign-team", "claude-foreign-seat", "claude-missing-start", "claude-old-start",
        "claude-wrong-source", "claude-missing-source", "claude-missing-id", "claude-malformed", "claude-missing",
        "codex-hook-shape", "codex-matching-team", "codex-foreign-team", "codex-matching-seat", "codex-foreign-seat",
        "codex-missing-start", "codex-old-start", "codex-missing-id", "codex-blank-id", "codex-malformed", "codex-missing",
        "claude-clear-matching", "claude-clear-request-startup", "claude-startup-request-clear",
        "claude-clear-foreign-team", "claude-clear-foreign-seat", "claude-clear-foreign-start",
        "claude-clear-relative-transcript", "codex-clear-source-ignored"])
def test_recovery_session(tmp_path, harness, change, expected, source):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_recovery_session import recovery_session

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    transcript = str(tmp_path / "transcript.jsonl")
    if harness == "claude":
        record = {"start_id": "start-1", "session_id": "conversation-1", "source": "startup",
                  "transcript_path": transcript}
        path = tmp_path / ".session.json"
    else:
        record = {"harness": "codex", "source": "startup", "start_id": "start-1",
                  "thread_id": "conversation-1", "rollout": transcript}
        path = tmp_path / ".thread.json"
    if isinstance(change, dict):
        for key, value in change.items():
            if value is None:
                record.pop(key, None)
            else:
                record[key] = value
        files.write_text(path, json.dumps(record))
    elif change == "malformed":
        files.write_text(path, '{"start_id":')
    files.read_text = Mock(wraps=files.read_text)
    files.read_bytes = Mock(wraps=files.read_bytes)
    result = recovery_session(files, tmp_path, harness=harness, team="product-alpha", seat="orc", start_id="start-1",
                              source=source)
    assert result == (("conversation-1", transcript) if expected else None)
    for read in (files.read_text, files.read_bytes):
        assert all(str(call.args[0]) != transcript for call in read.call_args_list)


@pytest.mark.parametrize("kind,change,added", [
    ("resume", {}, False),
    ("resume", {"conversation_id": "conflicting-conversation"}, False),
    ("resume", {"start_id": "start-2", "conversation_id": "conversation-second"}, True),
    ("compact", {}, False),
    ("compact", {"delivered_at": "2026-01-01T00:02:00Z"}, False),
    ("compact", {"delivery_id": "recovery-456"}, True),
    ("clear", {}, False),
    ("clear", {"observed_at": "2026-01-01T00:03:00+00:00"}, False),
    ("clear", {"conversation_id": "conversation-second", "transcript_path": "/second.jsonl",
               "observed_at": "2026-01-01T00:03:00+00:00"}, True),
    ("clear-replay", {"observed_at": "2026-01-01T00:04:00+00:00"}, False),
    ("clear", {"conversation_id": "conversation-first"}, False),
    ("clear", {"transcript_path": "relative.jsonl"}, None),
    ("clear", {"observed_at": "not-a-time"}, None),
    ("clear", {"observed_at": "2026-01-01T00:03:00+01:00"}, None),
], ids=["duplicate", "conflicting", "new-start", "duplicate-compact", "immutable-compact", "second-token-same-time",
        "clear-duplicate", "clear-reobserved", "clear-new-conversation", "clear-superseded-replay",
        "clear-original-conversation", "clear-relative-path", "clear-invalid-observation", "clear-non-utc-observation"])
def test_launch_history_append(tmp_path, kind, change, added):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    history = LaunchHistory(files, tmp_path)
    record = {"team": "product-alpha", "seat": "orc", "start_id": "start-1",
              "conversation_id": "conversation-first", "kind": "resume", "started_at": "2026-01-01T00:00:00Z"}
    if kind == "compact":
        record = {"team": "product-alpha", "seat": "orc", "start_id": "start-1",
                  "kind": "compact", "delivery_id": "recovery-123", "delivered_at": "2026-01-01T00:01:00Z"}
    elif kind in ("clear", "clear-replay"):
        history.append(record)
        launch = record
        record = {"team": "product-alpha", "seat": "orc", "start_id": "start-1", "kind": "clear",
                  "conversation_id": "conversation-clear", "transcript_path": "/first.jsonl",
                  "observed_at": "2026-01-01T00:02:00+00:00"}
        if kind == "clear-replay":
            history.append(record)
            newest = record | {"conversation_id": "conversation-second", "transcript_path": "/second.jsonl",
                               "observed_at": "2026-01-01T00:03:00+00:00"}
            history.append(newest)
    history.append(record)
    path = tmp_path / ".recovery-launches.jsonl"
    prefix = files.read_bytes(path)
    if added is None:
        with pytest.raises(ValueError):
            history.append(record | change)
        assert files.read_bytes(path) == prefix
        return
    history.append({**record, **change})
    result = files.read_bytes(path)
    assert result.startswith(prefix)
    if added:
        assert [json.loads(line) for line in result[len(prefix):].splitlines()] == [record | change]
    else:
        assert result == prefix
    if kind == "clear-replay":
        assert history.current("product-alpha", "orc", "start-1") == launch
        assert history.latest_binding("product-alpha", "orc", "start-1") == newest


@pytest.mark.parametrize("case,team,seat,start_id,current,binding", [
    ("no-clear", "product-alpha", "orc", "start-1", "launch", "launch"),
    ("clear", "product-alpha", "orc", "start-1", "launch", "clear"),
    ("original", "product-alpha", "orc", "start-1", "launch", "launch"),
    ("foreign-team", "product-alpha", "orc", "start-1", "launch", "launch"),
    ("foreign-seat", "product-alpha", "orc", "start-1", "launch", "launch"),
    ("clear", "product-beta", "orc", "start-1", "beta", "beta"),
    ("clear", "product-alpha", "writer", "start-1", "writer", "writer"),
    ("old-start", "product-alpha", "orc", "start-1", None, None),
    ("old-start", "product-alpha", "orc", "start-2", "newer", "newer"),
], ids=["no-clear", "clear", "clear-original-conversation", "foreign-team-clear", "foreign-seat-clear",
        "foreign-team-query", "foreign-seat-query", "old-start", "new-start"])
def test_launch_history_latest_binding(tmp_path, case, team, seat, start_id, current, binding):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    history = LaunchHistory(files, tmp_path)
    launch = {"team": "product-alpha", "seat": "orc", "start_id": "start-1", "kind": "resume",
              "conversation_id": "conversation-first", "started_at": "2026-01-01T00:00:00Z"}
    beta = launch | {"team": "product-beta", "conversation_id": "beta-conversation"}
    writer = launch | {"seat": "writer", "conversation_id": "writer-conversation"}
    newer = launch | {"start_id": "start-2", "conversation_id": "newer-conversation",
                      "started_at": "2026-01-01T00:04:00Z"}
    clear = {"team": "product-alpha", "seat": "orc", "start_id": "start-1", "kind": "clear",
             "conversation_id": "conversation-clear", "transcript_path": "/clear.jsonl",
             "observed_at": "2026-01-01T00:02:00Z"}
    for row in (launch, beta, writer):
        history.append(row)
    if case == "old-start":
        history.append(newer)
    if case != "no-clear":
        clear |= {"original": {"conversation_id": "conversation-first"},
                  "foreign-team": {"team": "product-beta"}, "foreign-seat": {"seat": "writer"}}.get(case, {})
        before = files.read_bytes(tmp_path / ".recovery-launches.jsonl")
        history.append(clear)
        if case in ("original", "old-start"):
            assert files.read_bytes(tmp_path / ".recovery-launches.jsonl") == before
    rows = {"launch": launch, "beta": beta, "writer": writer, "newer": newer, "clear": clear, None: None}
    assert history.current(team, seat, start_id) == rows[current]
    assert history.latest_binding(team, seat, start_id) == rows[binding]


@pytest.mark.parametrize("with_compact", [False, True], ids=["launches-only", "with-compact"])
@pytest.mark.parametrize("team,seat,start_id,expected", [
    ("product-alpha", "orc", "start-2", "second"),
    ("product-alpha", "orc", "start-1", None),
    ("product-alpha", "orc", "missing", None),
    ("product-beta", "orc", "start-1", "beta"),
    ("product-beta", "orc", "start-2", None),
    ("product-alpha", "writer", "start-2", None),
], ids=["current", "old", "missing", "other-stem", "foreign-start", "foreign-seat"])
def test_launch_history_current(tmp_path, team, seat, start_id, expected, with_compact):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    history = LaunchHistory(files, tmp_path)
    first = {"team": "product-alpha", "seat": "orc", "start_id": "start-1",
             "conversation_id": "conversation-first", "kind": "resume", "started_at": "2026-01-01T00:00:00Z"}
    second = {**first, "start_id": "start-2", "conversation_id": "conversation-second",
              "started_at": "2026-01-02T00:00:00Z"}
    beta = {**first, "team": "product-beta", "conversation_id": "conversation-beta"}
    for record in (first, beta, second):
        history.append(record)
    if with_compact:
        history.append({"team": "product-alpha", "seat": "orc", "start_id": "start-2",
                        "kind": "compact", "delivered_at": "2026-01-02T00:01:00Z"})
    assert history.current(team, seat, start_id) == {"second": second, "beta": beta, None: None}[expected]


@pytest.mark.parametrize("with_compact", [False, True], ids=["launches-only", "with-compact"])
@pytest.mark.parametrize("team,seat,start_id,expected", [
    ("product-alpha", "orc", "start-4", ["second", "first"]),
    ("product-alpha", "orc", "start-2", []),
    ("product-alpha", "orc", "missing", []),
    ("product-beta", "orc", "start-4", []),
    ("product-alpha", "writer", "start-4", []),
], ids=["bound-newest-first", "old", "missing", "foreign-team", "foreign-seat"])
def test_launch_history_prior(tmp_path, team, seat, start_id, expected, with_compact):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    history = LaunchHistory(files, tmp_path)
    first = {"team": "product-alpha", "seat": "orc", "start_id": "start-1",
             "conversation_id": "conversation-first", "kind": "resume", "started_at": "2026-01-01T00:00:00Z"}
    second = {**first, "start_id": "start-2", "conversation_id": "conversation-second",
              "started_at": "2026-01-02T00:00:00Z"}
    unbound = {**first, "start_id": "start-3", "kind": "start", "conversation_id": None,
               "started_at": "2026-01-03T00:00:00Z"}
    current = {**first, "start_id": "start-4", "conversation_id": "conversation-current",
               "started_at": "2026-01-04T00:00:00Z"}
    beta = {**first, "team": "product-beta", "conversation_id": "conversation-beta"}
    for record in (first, beta, second, unbound, current):
        history.append(record)
    if with_compact:
        history.append({"team": "product-alpha", "seat": "orc", "start_id": "start-4",
                        "kind": "compact", "delivered_at": "2026-01-04T00:01:00Z"})
    assert history.prior(team, seat, start_id) == [{"first": first, "second": second}[name] for name in expected]


@pytest.mark.parametrize("team,seat,start_id,delivery_id,expected", [
    ("product-alpha", "orc", "start-1", "recovery-123", "first"),
    ("product-alpha", "orc", "start-1", "recovery-456", "second"),
    ("product-alpha", "orc", "start-1", "recovery-missing", None),
    ("product-alpha", "orc", "start-1", "2026-01-01T00:01:00Z", None),
    ("product-beta", "orc", "start-1", "recovery-123", None),
    ("product-alpha", "writer", "start-1", "recovery-123", None),
    ("product-alpha", "orc", "start-2", "recovery-123", None),
], ids=["first", "second-same-time", "missing-delivery", "legacy-time-not-proof",
        "foreign-team", "foreign-seat", "foreign-start"])
def test_launch_history_compaction(tmp_path, team, seat, start_id, delivery_id, expected):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    history = LaunchHistory(files, tmp_path)
    legacy = {"team": "product-alpha", "seat": "orc", "start_id": "start-1", "kind": "compact",
              "delivered_at": "2026-01-01T00:01:00Z"}
    files.write_text(tmp_path / ".recovery-launches.jsonl", json.dumps(legacy) + "\n")
    first = legacy | {"delivery_id": "recovery-123"}
    second = legacy | {"delivery_id": "recovery-456"}
    history.append(first)
    history.append(second)
    assert history.compaction(team, seat, start_id, delivery_id) == {"first": first, "second": second, None: None}[expected]


@pytest.mark.parametrize("case", [
    "missing-thread", "wrong-team", "wrong-seat", "wrong-start", "matching-thread",
    "early-end", "ended", "replaced-start", "superseded", "known-resume", "token-resume",
    "claude-thread", "claude-session", "claude-ended", "failed-spawn-resume", "malformed-history", "torn-history",
])
def test_launch_history_settle(tmp_path, case):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    thread_path = tmp_path / ".thread.json"
    history_path = tmp_path / ".recovery-launches.jsonl"
    thread = {"team": "product-alpha", "seat": "orc", "start_id": "start-1", "thread_id": "thread-1"}
    changes = {"wrong-team": {"team": "product-beta"}, "wrong-seat": {"seat": "writer"},
               "wrong-start": {"start_id": "start-0"}}
    if case in changes or case in ("matching-thread", "known-resume", "claude-thread", "claude-ended"):
        files.write_text(thread_path, json.dumps(thread | changes.get(case, {})))
    if case == "claude-session":
        files.write_text(tmp_path / ".session.json", json.dumps({
            "start_id": "start-1", "session_id": "session-1", "source": "startup",
            "transcript_path": str(tmp_path / "transcript.jsonl"),
        }))
    binding = {"kind": "resume", "conversation_id": "resume-from-argv"} if case in (
        "known-resume", "token-resume", "failed-spawn-resume") else {"kind": "start", "conversation_id": None}
    if case == "token-resume":
        binding["delivery_id"] = "recovery-123"
    draft = LaunchHistory.draft(str(tmp_path), "product-alpha", "orc", "start-1", 1767225600, binding)
    rec = {"start_id": "start-2" if case == "replaced-start" else "start-1",
           "starting_at": 1767225600, "started_at": 1767225590 if case == "early-end" else 1767225600,
           "address": "seat-terminal", "harness": "claude" if case.startswith("claude-") else "codex",
           "launch_draft": draft}
    if case == "failed-spawn-resume":
        rec.pop("address")
    if case in ("early-end", "ended", "claude-ended"):
        rec["ended_at"] = 1767225599 if case == "early-end" else 1767225601
    old = {"team": "product-alpha", "seat": "orc", "start_id": "start-old", "kind": "resume",
           "conversation_id": "old-thread", "started_at": "2025-12-31T00:00:00+00:00"}
    if case in ("malformed-history", "torn-history"):
        later = old | {"start_id": "start-later", "conversation_id": "later-thread"}
        suffix = '{}\n' + json.dumps(later) + "\n" if case == "malformed-history" else '{"team":'
        files.write_text(history_path, json.dumps(old) + "\n" + suffix)
        rec["ended_at"] = 1767225601
        before = files.read_bytes(history_path)
    logs = []
    if case in ("malformed-history", "torn-history"):
        expected_record = {"team": "product-alpha", "seat": "orc", "start_id": "start-1",
                           "kind": "start", "conversation_id": None, "started_at": "2026-01-01T00:00:00+00:00"}
        for _ in range(2):
            assert LaunchHistory.settle(files, logs.append, "orc", rec) is False
            assert files.read_bytes(history_path) == before
            assert rec["launch_draft"]["seat_home"] == str(tmp_path)
            assert rec["launch_draft"]["record"] == expected_record
            assert len(logs) == 1
            assert logs[0].startswith("fault:")
            rec = json.loads(json.dumps(rec))
        return
    LaunchHistory.settle(files, logs.append, "orc", rec, superseded=case in ("superseded", "failed-spawn-resume"))
    if case in ("missing-thread", "wrong-team", "wrong-seat", "wrong-start", "early-end", "claude-thread"):
        assert rec["launch_draft"] == draft
        assert not files.exists(history_path)
        assert logs == []
        return
    expected = {"team": "product-alpha", "seat": "orc", "start_id": "start-1",
                "kind": "resume" if case in ("known-resume", "token-resume", "failed-spawn-resume") else "start",
                "conversation_id": {"matching-thread": "thread-1", "known-resume": "resume-from-argv",
                                    "token-resume": "resume-from-argv", "claude-session": "session-1"}.get(case),
                "started_at": "2026-01-01T00:00:00+00:00",
                **({"delivery_id": "recovery-123"} if case == "token-resume" else {})}
    assert rec["launch_draft"] is None
    assert [json.loads(line) for line in files.read_text(history_path).splitlines()] == [expected]
    assert logs == []
    before = files.read_bytes(history_path)
    files.write_text(thread_path, json.dumps(thread))
    LaunchHistory.settle(files, logs.append, "orc", rec)
    assert files.read_bytes(history_path) == before
    assert rec["launch_draft"] is None
    assert logs == []


def test_launch_history_supersede_preserves_failed_write_until_repair(tmp_path):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(clock=FakeClock())
    files.ensure_folder(tmp_path)
    history_path = tmp_path / ".recovery-launches.jsonl"
    thread_path = tmp_path / ".thread.json"
    files.write_text(history_path, '{"team":')
    files.write_text(thread_path, json.dumps({"team": "product-alpha", "seat": "orc",
                                             "start_id": "start-1", "thread_id": "thread-1"}))
    rec = {"start_id": "start-1", "starting_at": 1767225600, "started_at": 1767225600,
           "address": "seat-terminal", "harness": "codex",
           "launch_draft": LaunchHistory.draft(str(tmp_path), "product-alpha", "orc", "start-1", 1767225600,
                                               {"kind": "start", "conversation_id": None})}
    logs = []
    LaunchHistory.supersede(files, logs.append, "orc", rec)
    assert files.read_text(history_path) == '{"team":'
    assert len(logs) == 1
    rec = json.loads(json.dumps(rec))
    rec.update({"start_id": "start-2", "starting_at": 1767225660, "started_at": 1767225660,
                "address": "new-terminal", "harness": "codex",
                "launch_draft": LaunchHistory.draft(str(tmp_path), "product-alpha", "orc", "start-2", 1767225660,
                                                    {"kind": "start", "conversation_id": None})})
    files.write_text(thread_path, json.dumps({"team": "product-alpha", "seat": "orc",
                                             "start_id": "start-2", "thread_id": "thread-2"}))
    assert LaunchHistory.settle(files, logs.append, "orc", rec) is False
    assert files.read_text(history_path) == '{"team":'
    assert len(logs) == 1
    rec = json.loads(json.dumps(rec))
    files.write_text(history_path, "")
    assert LaunchHistory.settle(files, logs.append, "orc", rec) is True
    assert [json.loads(line) for line in files.read_text(history_path).splitlines()] == [
        {"team": "product-alpha", "seat": "orc", "start_id": "start-1", "kind": "start",
         "conversation_id": "thread-1", "started_at": "2026-01-01T00:00:00+00:00"},
        {"team": "product-alpha", "seat": "orc", "start_id": "start-2", "kind": "start",
         "conversation_id": "thread-2", "started_at": "2026-01-01T00:01:00+00:00"},
    ]
    assert len(logs) == 1
