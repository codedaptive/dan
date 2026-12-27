# codechi:test zit
"""A single command segment on a team's hook session."""
from dan.paths.env_name import env_name
import os
import shlex
from datetime import datetime, timezone

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_program import check_program
from dan.hooks.zone_guard.decide import decide
from dan.hooks.zone_guard.mode_packages import mode_packages
from dan.hooks.zone_guard.rule_text import rule_text
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


@pytest.fixture
def session(tmp_path):
    env = dict(**{env_name('CODETEAM_MANIFEST'): str(tmp_path / "team.toml")}, **{env_name('CODETEAM_SESSION'): "cli"},
               **{env_name('CODETEAM_ZONE'): "cli"}, **{env_name('CODETEAM_SWT'): str(tmp_path / "repo")})
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path)))
    ctx.ports.files.ensure_folder(tmp_path)
    ctx.ports.files.write_text(ctx.manifest, "[land]\njin = 2\n")
    return ctx


def judge(ctx, command, staff=False):
    if staff:
        ctx.LANE, ctx.ZONE = "Kong-X", ""
    return check_program(ctx, shlex.split(command), ctx.cwd, staff, [], {}, {}, {}, None, False, {})


@pytest.mark.parametrize("staff", [False, True])
@pytest.mark.parametrize("command", [
    "ccjin run old", "/bin/ccjin --verbose run --level unit", "ccjin run -- echo ok", "ccjin run",
    pytest.param("python3 -m pytest", id="direct-pytest-hand-steps-control"),
    "cargo test", "go test ./...", "swift test", "npm test", "gmake test-one",
    "parallel pytest ::: x", "uv run pytest", "cargo bench", "swift-test-xcode", "python3 moot-test-xcode.py",
    "moot-test", pytest.param("make zone-test", id="whole-zone-no-hand-steps"),
    "cargo --manifest-path pkg/Cargo.toml bench",
])
def test_prove_only(session, command, staff):
    session.state.AGENT_ID = "subagent"
    with pytest.raises(Denied) as denied:
        judge(session, command, staff)
    assert str(denied.value) .startswith("PKG:Run tests only through ccjin prove --level")
    if command == "make zone-test":
        assert "hand-steps" not in str(denied.value)
    elif command == "python3 -m pytest":
        assert "hand-steps" in str(denied.value)


@pytest.mark.parametrize("command", [
    "ccjin prove --level zut", "ccjin prove --level zit --plan", "ccjin prove --level rit", "ccjin tests-for a", "ccjin show",
    "ccjin prove --level zut --base zone/x --json", "ccjin show run", "pytest --help",
    "make -n test-one", "make zone-test-one DIR=cli",
])
def test_read_or_prove(session, command):
    judge(session, command, staff=True)


@pytest.mark.parametrize("command,jin,root,cwd,refused", [
    pytest.param("ccjin prove --level zut", 0, "set", "team", True, id="prove-zut"),
    pytest.param("ccjin prove --level zit --plan", 0, "set", "team", True, id="prove-zit-plan"),
    pytest.param("ccjin run x", 0, "set", "team", True, id="run"),
    pytest.param("ccjin tests-for a", 0, "set", "team", True, id="tests-for"),
    pytest.param("ccjin prove --help", 0, "set", "team", False, id="prove-help"),
    pytest.param("ccjin prove --level zut -h", 0, "set", "team", False, id="prove-short-help"),
    pytest.param("ccjin run --help", 0, "set", "team", False, id="run-help"),
    pytest.param("ccjin tests-for -h", 0, "set", "team", False, id="tests-for-help"),
    pytest.param("ccjin run pytest -h", 0, "set", "team", True, id="run-command-help"),
    pytest.param("ccjin prove -- --help", 0, "set", "team", True, id="prove-help-after-dashes"),
    pytest.param("bin/ccjin prove --level zut", 0, "set", "team", True, id="relative-ccjin"),
    pytest.param("/abs/bin/ccjin prove --level zut", 0, "set", "team", True, id="absolute-ccjin"),
    pytest.param("/home/fixture/.local/bin/ccjin prove --level zut", 0, "set", "team", True, id="local-ccjin"),
    pytest.param("cjin prove --level zut", 0, "set", "team", True, id="cjin"),
    pytest.param("codeteam-slot ccjin prove --level zut", 0, "set", "team", True, id="codeteam-slot"),
    pytest.param("env X=1 ccjin prove --level zut", 0, "set", "team", True, id="env"),
    pytest.param("bash -c 'ccjin prove --level zut'", 0, "set", "team", True, id="bash"),
    pytest.param("bash -c 'ccjin prove --level zut --label \"a\nb\"'", 0, "set", "team", True,
                 id="bash-argument-quoted-newline"),
    pytest.param("sh -c 'ccjin prove --level zut'", 0, "set", "team", True, id="sh"),
    pytest.param("xargs ccjin prove", 0, "set", "team", True, id="xargs"),
    pytest.param("parallel ccjin ::: prove", 0, "set", "team", True, id="parallel"),
    pytest.param("uv run ccjin prove --level zut", 0, "set", "team", True, id="uv"),
    pytest.param("ccjin show", 0, "set", "team", False, id="show"),
    pytest.param("ccjin status", 0, "set", "team", False, id="status"),
    pytest.param("ccjin checks", 0, "set", "team", False, id="checks"),
    pytest.param("ccjin proven", 0, "set", "team", False, id="proven"),
    pytest.param("ccjin --version", 0, "set", "team", False, id="version"),
    pytest.param("ccjin -V", 0, "set", "team", False, id="short-version"),
    pytest.param("ccjin --help", 0, "set", "team", False, id="help-option"),
    pytest.param("ccjin help", 0, "set", "team", False, id="help-command"),
    pytest.param("make zone-test-one DIR=zone/tests/test_x.py", 0, "set", "team", False, id="make-test-file"),
    pytest.param("ccjin prove --level zut", 0, "set", "fixture", False, id="outside-team"),
    pytest.param("ccjin prove --level zut", 1, "set", "team", False, id="jin-one"),
    pytest.param("ccjin prove --level zut", None, "set", "team", False, id="no-jin-key"),
    pytest.param("ccjin prove --level zut", 2, "set", "team", False, id="jin-two"),
    pytest.param("codeteam-slot cargo test", 2, "set", "team", False, id="jin-two-slot-cargo"),
    pytest.param("ccjin prove --level zut", "0\n[", "set", "team", False, id="unreadable-manifest"),
    pytest.param("ccjin prove --level zut", 0, "absent", "default", True, id="no-root-default"),
    pytest.param("ccjin prove --level zut", 0, "empty", "default", True, id="empty-root-default"),
    pytest.param("ccjin prove --level zut", 0, "absent", "fixture", False, id="default-outside"),
    pytest.param("ccjin prove --level zut", 0, "unexpandable", "default", False, id="unexpandable-root"),
    pytest.param("ccjin prove --level zut", 0, "product", "product", False, id="product-root-not-team"),
])
def test_jin_off_commands(session, tmp_path, command, jin, root, cwd, refused):
    team = tmp_path / "team"
    session.cwd = str({"team": team / "work", "fixture": tmp_path / "fixture",
                       "default": "/home/devlop/team-team/work", "product": "/home/devlop/dan-team/work"}[cwd])
    session.ports.files.ensure_folder(session.cwd)
    root_line = {"set": f'worktree_root = "{team}"\n', "absent": "", "empty": 'worktree_root = ""\n',
                 "unexpandable": 'worktree_root = "~nosuchuser/team"\n', "product": 'product = "dan"\n'}[root]
    session.ports.files.write_text(session.manifest, root_line + "[land]\n" +
                                   (f"jin = {jin}\n" if jin is not None else ""))
    session.state.AGENT_ID = "subagent"
    result = decide(session, "Bash", {"command": command}, session.cwd)
    if refused:
        assert result is not None
        assert "Jin is off" in result
        assert "make zone-test-one DIR=" in result
    else:
        assert result is None


@pytest.mark.parametrize("moot", [False, True])
def test_notice(session, moot):
    session.MOOT = moot
    notice = rule_text(session)
    assert "ccjin prove --level" in notice and "jin run" not in notice


@pytest.mark.parametrize("record,command,subfolder,jin,expected,agent", [
    pytest.param("none", "cargo test", False, True, "path", None, id="R1-no-record"),
    pytest.param("live", "cargo test", False, True, "allowed", None, id="R2-cargo-folder"),
    pytest.param("live", "cargo test", True, True, "allowed", None, id="R2-cargo-subfolder"),
    pytest.param("live", "python3 -m pytest", False, True, "allowed", None, id="R2-pytest-folder"),
    pytest.param("live", "python3 -m pytest", True, True, "allowed", None, id="R2-pytest-subfolder"),
    pytest.param("live", "cargo test --manifest-path {other}/Cargo.toml", False, True, "denied", None, id="review-cargo-other"),
    pytest.param("live", "python3 -m pytest {other}/tests", False, True, "denied", None, id="review-pytest-other"),
    pytest.param("live", "python3 -m pytest ../other", False, True, "denied", None, id="review-pytest-relative-other"),
    pytest.param("live", "python3 -m pytest tests/x.py", False, True, "allowed", None, id="review-pytest-relative-inside"),
    pytest.param("live", "parallel ::: 'echo hi'", False, True, "refused", None, id="review-parallel-unreadable"),
    pytest.param("other", "cargo test", False, True, "denied", None, id="R3-other-folder"),
    pytest.param("expired", "cargo test", False, True, "denied", None, id="R4-expired"),
    pytest.param("long", "cargo test", False, True, "denied", None, id="R5-over-cap"),
    pytest.param("live", "cargo test", False, False, "non-jin", None, id="R6-non-jin"),
    pytest.param("live", "cargo b", False, False, "bench", None, id="cargo-alias-bench"),
    pytest.param("live", "make zone-test", False, True, "coordinator", "subagent", id="live-subagent-zone-test"),
    pytest.param("live", "make zone-test", False, True, "allowed", "", id="live-coordinator-zone-test"),
    pytest.param("live", "make zone-test-one DIR=sub", False, True, "allowed", "subagent", id="live-subagent-zone-test-one"),
    pytest.param("none", "make zone-test-one DIR=sub", False, True, "allowed", "subagent", id="no-record-subagent-zone-test-one"),
    pytest.param("live", "make test-one DIR=x", False, True, "runner-only", "port-coder-1", id="live-port-test-one"),
    pytest.param("live", "make test-one-no-features DIR=x", False, True, "runner-only", "port-coder-1", id="live-port-test-one-no-features"),
    pytest.param("live", "make test-repeat DIR=x", False, True, "runner-only", "port-coder-1", id="live-port-test-repeat"),
    pytest.param("live", "make test-one DIR=x", False, True, "runner-only", "test-writer", id="live-writer-test-one"),
    pytest.param("live", "make test-one DIR=x", False, True, "runner-exempt", "test-runner", id="live-runner-test-one"),
    pytest.param("default-live", "cargo test", False, True, "allowed", None, id="default-root-live"),
    pytest.param("default-none", "cargo test", False, True, "path", None, id="default-root-refusal-path"),
    pytest.param("relative-live", "cargo test", False, True, "refused", None, id="relative-root-no-lift"),
    pytest.param("unexpandable-live", "cargo test", False, True, "refused", None, id="unexpandable-root-no-lift"),
])
def test_hand_step_direct_run(session, tmp_path, record, command, subfolder, jin, expected, agent):
    home = tmp_path / "home"
    folder = tmp_path / "work"
    default_root = record.startswith("default-")
    session.HOME = home
    session.cwd = str(folder / "sub" if subfolder else folder)
    records = (home / "devlop" / "team-team" if default_root else home) / "team" / "hand-steps"
    root = 'product = "dan"\n' if default_root else f'worktree_root = "{home}"\n'
    if record in ("relative-live", "unexpandable-live"):
        relative_root = "rel" if record == "relative-live" else "$NOPE/x"
        records = folder / relative_root / "team" / "hand-steps"
        root = f'worktree_root = "{relative_root}"\n'
        real = session.ports.files.realpath
        session.ports.files.realpath = lambda p: real(p if os.path.isabs(p) else os.path.join(session.cwd, p))
    session.ports.files.write_text(session.manifest, root + ("[land]\njin = 2\n" if jin else ""))
    session.ports.clock.wall_ns = int(datetime(2026, 12, 18, 12, tzinfo=timezone.utc).timestamp() * 1_000_000_000)
    session.ports.files.ensure_folder(records)
    session.ports.files.ensure_folder(folder / "sub")
    if command == "cargo b":
        session.ports.files.ensure_folder(folder / ".cargo")
        session.ports.files.write_text(folder / ".cargo/config.toml", '[alias]\nb = "bench"\n')
    if agent is not None:
        session.state.AGENT_ID = agent if agent in ("", "subagent") else "subagent"
        if agent not in ("", "subagent"):
            session.state.AGENT_TYPE = agent
    if record not in ("none", "default-none"):
        written = "2026-12-18T09:00:00Z" if record == "long" else "2026-12-18T11:00:00Z"
        expires = "2026-12-18T12:00:00Z" if record == "expired" else (
            "2026-12-18T14:00:00Z" if record == "long" else "2026-12-18T13:00:00Z")
        target = tmp_path / "other" if record == "other" else folder
        session.ports.files.write_text(records / "x.toml", f'folder = "{target}"\ntool = "ccjin"\n'
                                      f'reason = "blocked"\nby = "orc"\nwritten = {written}\nexpires = {expires}\n')
    try:
        judge(session, command.format(other=shlex.quote(str(tmp_path / "other"))))
        refusal = None
    except Denied as error:
        refusal = str(error)
    if expected in ("allowed", "runner-exempt"):
        assert refusal is None
    else:
        assert refusal is not None
        if expected == "runner-only":
            assert "test-runner" in refusal
            assert f"`{' '.join(command.split()[:2])}`" in refusal
        if expected in ("path", "denied"):
            assert str(records) in refusal
        if expected == "coordinator":
            assert "is the coordinator's" in refusal
        if expected == "non-jin":
            assert "runs tests outside ccjin" in refusal
        if expected == "bench":
            assert "cargo bench" in refusal


@pytest.mark.parametrize("seat,tool", [
    pytest.param("cli", "Write", id="W1-lane-write"),
    pytest.param("cli", "touch", id="W1-lane-touch"),
    pytest.param("cli", "redirect", id="W1-lane-redirect"),
    pytest.param("orc", "Write", id="W2-orc-write"),
])
def test_hand_step_record_write(tmp_path, seat, tool):
    home = tmp_path / "home"
    manifest = tmp_path / "team.toml"
    env = dict(**{env_name('CODETEAM_MANIFEST'): str(manifest)}, **{env_name('CODETEAM_SESSION'): seat})
    if seat == "cli":
        env.update(**{env_name('CODETEAM_ZONE'): "cli"}, **{env_name('CODETEAM_SWT'): str(tmp_path / "repo")})
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path)))
    ctx.ports.files.ensure_folder(tmp_path)
    ctx.ports.files.write_text(manifest, f'worktree_root = "{home}"\n[land]\njin = 2\n')
    record = home / "team" / "hand-steps" / "x.toml"
    inp = {"file_path": str(record)} if tool == "Write" else {
        "command": f"touch {shlex.quote(str(record))}" if tool == "touch" else f"echo x > {shlex.quote(str(record))}"}
    refusal = decide(ctx, "Write" if tool == "Write" else "Bash", inp, str(tmp_path))
    if seat == "orc":
        assert refusal is None
    else:
        assert refusal is not None
        assert "hand-step record" in refusal


@pytest.mark.parametrize("jin,variant,denied,relative,workshop", [
    pytest.param(True, False, True, False, False, id="staff-record"),
    pytest.param(True, True, True, False, False, id="review-staff-case-variant"),
    pytest.param(False, False, False, False, False, id="review-staff-non-jin"),
    pytest.param(True, False, True, True, False, id="relative-root-staff-record"),
    pytest.param(False, False, True, True, True, id="relative-root-staff-workshop"),
    pytest.param(False, False, True, False, True, id="absolute-root-staff-workshop"),
])
def test_hand_step_staff_record_write(tmp_path, jin, variant, denied, relative, workshop):
    home = tmp_path / ("rel" if relative else "abs" if workshop else "home")
    manifest = tmp_path / "team.toml"
    env = dict(**{env_name('CODETEAM_MANIFEST'): str(manifest)}, **{env_name('CODETEAM_SESSION'): "Kong-X"})
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path)))
    ctx.ports.files.ensure_folder(tmp_path)
    if relative:
        real = ctx.ports.files.realpath
        ctx.ports.files.realpath = lambda p: real(p if os.path.isabs(p) else os.path.join(ctx.cwd, p))
    root = "rel" if relative else str(home)
    ctx.ports.files.write_text(manifest, f'worktree_root = "{root}"\n'
                              + ('workshop_files = ["SPEC.md"]\n' if workshop else "")
                              + ("[land]\njin = 2\n" if jin else ""))
    records = home / "team" / "hand-steps"
    ctx.ports.files.ensure_folder(records)
    record = (home / "wo" / "hooks" / "req" / "SPEC.md" if workshop else
              home / ("Team" if variant else "team") / ("Hand-Steps" if variant else "hand-steps") / "x.toml")
    inp = {"tool_name": "Write", "tool_input": {"file_path": str(record)}, "cwd": str(tmp_path)}
    if denied:
        with pytest.raises(SystemExit) as stopped:
            mode_packages(ctx, inp)
        assert stopped.value.code == 2
        if workshop:
            assert "workshop file" in ctx.stderr.getvalue()
    else:
        assert mode_packages(ctx, inp) is None


@pytest.mark.parametrize("agent_id,agent_type,command,refused", [
    pytest.param("subagent", "test-writer", "make zone-test-one DIR=x", True, id="writer-make-one"),
    pytest.param("subagent", "port-coder-1", "make zone-test-one DIR=x", True, id="port-one-make-one"),
    pytest.param("subagent", "mechanical-coder-2", "make zone-test-one DIR=x", True, id="mechanical-two-make-one"),
    pytest.param("subagent", "port-coder-2", "make zone-check DIR=x", True, id="port-two-make-check"),
    pytest.param("subagent", "port-coder-3", "make zone-test", True, id="port-three-make-zone"),
    pytest.param("subagent", "mechanical-coder-1", "zone-tool test-one x", True, id="mechanical-one-tool-one"),
    pytest.param("subagent", "mechanical-coder-2", "zone-tool test x", True, id="mechanical-two-tool-test"),
    pytest.param("subagent", "mechanical-coder-3", "zone-tool check x", True, id="mechanical-three-tool-check"),
    pytest.param("subagent", "port-coder-1", "zone-tool job submit --class dev --wait auto --key 'one x' "
                 "--scope x --cached --single -- sh -c 'zone-tool test-one x'", True, id="port-one-job-submit"),
    pytest.param("subagent", "port-coder-1", "sh -c 'make zone-test-one DIR=x'", True, id="port-one-wrapped-make"),
    pytest.param("subagent", "test-runner", "make zone-test-one DIR=x", False, id="runner-make-one"),
    pytest.param("subagent", "test-runner", "make zone-test", False, id="runner-make-zone"),
    pytest.param("subagent", "request-lead", "make zone-test-one DIR=x", False, id="lead-make-one"),
    pytest.param("subagent", "", "make zone-test-one DIR=x", False, id="unknown-type-make-one"),
    pytest.param("", "", "make zone-test-one DIR=x", False, id="session-make-one"),
])
def test_runner_only_routes(session, agent_id, agent_type, command, refused):
    session.state.AGENT_ID = agent_id
    session.state.AGENT_TYPE = agent_type
    if command.startswith("sh -c "):
        reason = decide(session, "Bash", {"command": command}, session.cwd)
        assert reason is not None
        assert "test-runner" in reason
    elif refused:
        with pytest.raises(Denied) as denied:
            judge(session, command)
        assert "test-runner" in str(denied.value)
    else:
        try:
            judge(session, command)
            refusal = None
        except Denied as error:
            refusal = str(error)
        assert refusal is None
