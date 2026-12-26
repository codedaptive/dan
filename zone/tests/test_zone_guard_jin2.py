# codechi:test zit
"""A single command segment on a team's hook session."""
import shlex
from datetime import datetime, timezone
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.hooks.session import Session
from dan.hooks.zone_guard.check_program import check_program
from dan.hooks.zone_guard.decide import decide
from dan.hooks.zone_guard.mode_packages import mode_packages
from dan.hooks.zone_guard.rule_text import rule_text
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


@pytest.fixture
def session(tmp_path):
    env = dict(CODETEAM_MANIFEST=str(tmp_path / "team.toml"), CODETEAM_SESSION="cli",
               CODETEAM_ZONE="cli", CODETEAM_SWT=str(tmp_path / "repo"))
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path), files=FakeFiles(clock=FakeClock(), home=Path("/home"))))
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
    "python3 -m pytest", "cargo test", "go test ./...", "swift test", "npm test", "gmake test-one",
    "parallel pytest ::: x", "uv run pytest", "cargo bench", "swift-test-xcode", "python3 moot-test-xcode.py",
    "moot-test", "make zone-test", "cargo --manifest-path pkg/Cargo.toml bench",
])
def test_prove_only(session, command, staff):
    session.state.AGENT_ID = "subagent"
    with pytest.raises(Denied) as denied:
        judge(session, command, staff)
    assert str(denied.value) .startswith("PKG:Run tests only through ccjin prove --level")


@pytest.mark.parametrize("command", [
    "ccjin prove --level zut", "ccjin prove --level zit --plan", "ccjin prove --level rit", "ccjin tests-for a", "ccjin show",
    "ccjin prove --level zut --base zone/x --json", "ccjin show run", "pytest --help",
    "make -n test-one", "make zone-test-one DIR=cli",
])
def test_read_or_prove(session, command):
    judge(session, command, staff=True)


@pytest.mark.parametrize("moot", [False, True])
def test_notice(session, moot):
    session.MOOT = moot
    notice = rule_text(session)
    assert "ccjin prove --level" in notice and "jin run" not in notice


@pytest.mark.parametrize("record,command,subfolder,jin,expected", [
    pytest.param("none", "cargo test", False, True, "path", id="R1-no-record"),
    pytest.param("stem-none", "cargo test", False, True, "path", id="stem-no-record"),
    pytest.param("stem-live", "cargo test", False, True, "allowed", id="stem-live-record"),
    pytest.param("link-none", "cargo test", False, True, "path", id="stem-symlink-manifest"),
    pytest.param("empty-none", "cargo test", False, True, "path", id="empty-default-no-record"),
    pytest.param("empty-live", "cargo test", False, True, "allowed", id="empty-default-live-record"),
    pytest.param("relative-none", "cargo test", False, True, "path", id="relative-root-no-record"),
    pytest.param("live", "cargo test", False, True, "allowed", id="R2-cargo-folder"),
    pytest.param("live", "cargo test", True, True, "allowed", id="R2-cargo-subfolder"),
    pytest.param("live", "python3 -m pytest", False, True, "allowed", id="R2-pytest-folder"),
    pytest.param("live", "python3 -m pytest", True, True, "allowed", id="R2-pytest-subfolder"),
    pytest.param("live", "cargo test --manifest-path {other}/Cargo.toml", False, True, "denied", id="review-cargo-other"),
    pytest.param("live", "python3 -m pytest {other}/tests", False, True, "denied", id="review-pytest-other"),
    pytest.param("live", "python3 -m pytest ../other", False, True, "denied", id="review-pytest-relative-other"),
    pytest.param("live", "cargo test -C{other}", False, True, "denied", id="short-cargo-absolute"),
    pytest.param("live", "make test-one -C{other}", False, True, "denied", id="short-make-absolute"),
    pytest.param("live", "python3 -m pytest -c{other}/x.ini", False, True, "denied", id="short-pytest-absolute"),
    pytest.param("live", "python3 -m pytest -c../other/x.ini", False, True, "denied", id="short-pytest-relative"),
    pytest.param("live", "python3 -m pytest -c~/x.ini", False, True, "denied", id="short-pytest-home"),
    pytest.param("live", "cargo --manifest-path={other}/Cargo.toml test", False, True, "denied", id="long-cargo-equals"),
    pytest.param("live", "cargo test -C{{{other},x}}", False, True, "denied", id="short-cargo-brace-absolute"),
    pytest.param("live", "cargo test -C{{..,x}}", False, True, "denied", id="short-cargo-brace-parent"),
    pytest.param("live", "cargo test -C$HOME/x", False, True, "denied", id="short-cargo-env-home"),
    pytest.param("live", "cargo test -Wl,-L{other}", False, True, "denied", id="short-cargo-comma-absolute"),
    pytest.param("live", "python3 -m pytest {{{other},x}}", False, True, "denied", id="pytest-brace-absolute"),
    pytest.param("live", "python3 -m pytest $HOME/x", False, True, "denied", id="pytest-env-home"),
    pytest.param("live", "python3 -m pytest `{other}/gen`", False, True, "denied", id="pytest-backtick-absolute"),
    pytest.param("live", "cargo test -C`{other}`", False, True, "denied", id="short-cargo-backtick"),
    pytest.param("live", "{other}/bin/pytest tests", False, True, "denied", id="pytest-absolute-program"),
    pytest.param("live", "cargo test -C{other}/../work", False, True, "allowed", id="short-cargo-inside"),
    pytest.param("live", "python3 -m pytest -c../work/x.ini", False, True, "allowed", id="short-pytest-relative-inside"),
    pytest.param("live", "python3 -m pytest tests/x.py", False, True, "allowed", id="review-pytest-relative-inside"),
    pytest.param("live", "cargo test link/x", False, True, "denied", id="cargo-relative-symlink-outside"),
    pytest.param("live", "cargo test sub/x", False, True, "allowed", id="cargo-relative-inside"),
    pytest.param("live", "python3 -m pytest -c+{other}/x.ini", False, True, "denied", id="pytest-plus-option-outside"),
    pytest.param("live", "cargo test -/", False, True, "denied", id="short-slash-root"),
    pytest.param("live", "python3 -m pytest -c+../work/x.ini", False, True, "allowed", id="pytest-plus-option-inside"),
    pytest.param("live", "cargo test -W-L{other}", False, True, "denied", id="cargo-chained-option-outside"),
    pytest.param("live", "cargo test -W-L../work", False, True, "allowed", id="cargo-chained-option-inside"),
    pytest.param("live", "VAR={other} cargo test", False, True, "allowed", id="cargo-env-outside"),
    pytest.param("live", "PATH=$PATH:/opt/homebrew/bin cargo test", False, True, "allowed", id="cargo-env-path"),
    pytest.param("live", "PYTHONPATH={other} python3 -m pytest", False, True, "allowed", id="pytest-env-pythonpath"),
    pytest.param("live", "TMPDIR=/tmp/x cargo test", False, True, "allowed", id="cargo-env-tmpdir"),
    pytest.param("live", "cargo test @{other}/args", False, True, "denied", id="cargo-at-outside"),
    pytest.param("live", "cargo test +{other}/x", False, True, "denied", id="cargo-plus-outside"),
    pytest.param("live", "cargo test @sub", False, True, "allowed", id="cargo-at-inside"),
    pytest.param("live", "FOO=1 cargo test", False, True, "allowed", id="cargo-env-scalar"),
    pytest.param("live", "parallel ::: 'echo hi'", False, True, "refused", id="review-parallel-unreadable"),
    pytest.param("live", "make zone-test", False, True, "coordinator", id="review-zone-test-subagent"),
    pytest.param("other", "cargo test", False, True, "denied", id="R3-other-folder"),
    pytest.param("expired", "cargo test", False, True, "denied", id="R4-expired"),
    pytest.param("long", "cargo test", False, True, "denied", id="R5-over-cap"),
    pytest.param("live", "cargo test", False, False, "non-jin", id="R6-non-jin"),
])
def test_hand_step_direct_run(session, tmp_path, record, command, subfolder, jin, expected):
    home = tmp_path / "home"
    folder = tmp_path / "work"
    root = f'worktree_root = "{home}"\n'
    manifest = session.manifest
    if record.startswith("stem-"):
        root, home, record = "", Path("/home/devlop/team-team"), record[5:]
    elif record.startswith("link-"):
        root, home, record = "", Path("/home/devlop/team-other"), record[5:]
        manifest = tmp_path / "real" / "other.toml"
        session.ports.files.ensure_folder(manifest.parent)
        session.ports.files.remove(session.manifest)
        session.ports.files.symlink(session.manifest, manifest)
    elif record.startswith("empty-"):
        root, home, record = 'worktree_root = ""\n', Path("/home/devlop/team-team"), record[6:]
    elif record.startswith("relative-"):
        root, home, record = 'worktree_root = "rel/x"\n', tmp_path / "rel/x", record[9:]
    records = home / "team" / "hand-steps"
    session.ports.files.write_text(manifest, root + ("[land]\njin = 2\n" if jin else ""))
    session.ports.clock.wall_ns = int(datetime(2026, 12, 18, 12, tzinfo=timezone.utc).timestamp() * 1_000_000_000)
    session.ports.files.ensure_folder(records)
    session.ports.files.ensure_folder(folder / "sub")
    session.ports.files.ensure_folder(tmp_path / "other")
    session.ports.files.symlink(folder / "link", tmp_path / "other")
    session.cwd = str(folder / "sub" if subfolder else folder)
    if expected == "coordinator":
        session.state.AGENT_ID = "subagent"
    if record != "none":
        written = "2026-12-18T09:00:00Z" if record == "long" else "2026-12-18T11:00:00Z"
        expires = "2026-12-18T12:00:00Z" if record == "expired" else (
            "2026-12-18T14:00:00Z" if record == "long" else "2026-12-18T13:00:00Z")
        target = tmp_path / "other" if record == "other" else folder
        session.ports.files.write_text(records / "x.toml", f'folder = "{target}"\ntool = "ccjin"\n'
                                      f'reason = "blocked"\nby = "orc"\nwritten = {written}\nexpires = {expires}\n')
    try:
        formatted = command.format(other=shlex.quote(str(tmp_path / "other")))
        if "=" in command.split()[0]:
            session.check_command(session, formatted, session.cwd)
        else:
            judge(session, formatted)
        refusal = None
    except Denied as error:
        refusal = str(error)
    if expected == "allowed":
        assert refusal is None
    else:
        assert refusal is not None
        if expected in ("path", "denied"):
            assert str(records) in refusal
        if expected == "refused":
            assert "ccjin prove --level" in refusal
        if expected == "coordinator":
            assert "coordinator's" in refusal
        if expected == "non-jin":
            assert "runs tests outside ccjin" in refusal


@pytest.mark.parametrize("seat,tool", [
    pytest.param("cli", "Write", id="W1-lane-write"),
    pytest.param("stem", "Write", id="stem-lane-write"),
    pytest.param("cli", "touch", id="W1-lane-touch"),
    pytest.param("cli", "redirect", id="W1-lane-redirect"),
    pytest.param("orc", "Write", id="W2-orc-write"),
])
def test_hand_step_record_write(tmp_path, seat, tool):
    home = tmp_path / "home"
    manifest = tmp_path / "team.toml"
    env = dict(CODETEAM_MANIFEST=str(manifest), CODETEAM_SESSION="cli" if seat == "stem" else seat)
    if seat in ("cli", "stem"):
        env.update(CODETEAM_ZONE="cli", CODETEAM_SWT=str(tmp_path / "repo"))
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path), files=FakeFiles(clock=FakeClock(), home=Path("/home"))))
    ctx.ports.files.ensure_folder(tmp_path)
    root = "" if seat == "stem" else f'worktree_root = "{home}"\n'
    ctx.ports.files.write_text(manifest, root + '[land]\njin = 2\n')
    record = (Path("/home/devlop/team-team") if seat == "stem" else home) / "team" / "hand-steps" / "x.toml"
    inp = {"file_path": str(record)} if tool == "Write" else {
        "command": f"touch {shlex.quote(str(record))}" if tool == "touch" else f"echo x > {shlex.quote(str(record))}"}
    refusal = decide(ctx, "Write" if tool == "Write" else "Bash", inp, str(tmp_path))
    if seat == "orc":
        assert refusal is None
    else:
        assert refusal is not None
        assert "hand-step record" in refusal


@pytest.mark.parametrize("jin,variant,denied", [
    pytest.param(True, False, True, id="staff-record"),
    pytest.param(True, True, True, id="review-staff-case-variant"),
    pytest.param(False, False, False, id="review-staff-non-jin"),
])
def test_hand_step_staff_record_write(tmp_path, jin, variant, denied):
    home = tmp_path / "home"
    manifest = tmp_path / "team.toml"
    env = dict(CODETEAM_MANIFEST=str(manifest), CODETEAM_SESSION="Kong-X")
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path)))
    ctx.ports.files.ensure_folder(tmp_path)
    ctx.ports.files.write_text(manifest, f'worktree_root = "{home}"\n' + ("[land]\njin = 2\n" if jin else ""))
    records = home / "team" / "hand-steps"
    ctx.ports.files.ensure_folder(records)
    record = home / ("Team" if variant else "team") / ("Hand-Steps" if variant else "hand-steps") / "x.toml"
    inp = {"tool_name": "Write", "tool_input": {"file_path": str(record)}, "cwd": str(tmp_path)}
    if denied:
        with pytest.raises(SystemExit) as stopped:
            mode_packages(ctx, inp)
        assert stopped.value.code == 2
    else:
        assert mode_packages(ctx, inp) is None
