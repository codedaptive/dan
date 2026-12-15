"""A single command segment on a team's hook session."""
import shlex

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_program import check_program
from dan.hooks.zone_guard.rule_text import rule_text
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


@pytest.fixture
def session(tmp_path):
    env = dict(CODETEAM_MANIFEST=str(tmp_path / "team.toml"), CODETEAM_SESSION="cli",
               CODETEAM_ZONE="cli", CODETEAM_SWT=str(tmp_path / "repo"))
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
    "ccjin run old", "/bin/ccjin --verbose run --level unit", "ccjin run -- echo ok", "cjin run",
    "python3 -m pytest", "cargo test", "go test ./...", "swift test", "npm test", "gmake test-one",
    "parallel pytest ::: x", "uv run pytest", "cargo bench", "swift-test-xcode", "python3 moot-test-xcode.py",
    "moot-test", "make zone-test", "cargo --manifest-path pkg/Cargo.toml bench",
])
def test_prove_only(session, command, staff):
    session.state.AGENT_ID = "subagent"
    with pytest.raises(Denied) as denied:
        judge(session, command, staff)
    assert str(denied.value) == "PKG:Run tests only through cjin prove."


@pytest.mark.parametrize("command", [
    "ccjin prove", "ccjin prove --plan", "ccjin proven HEAD", "ccjin tests-for a", "ccjin show",
    "ccjin stats", "cjin prove --base zone/x --json", "ccjin show run", "pytest --help",
    "make -n test-one", "make zone-test-one DIR=cli",
])
def test_read_or_prove(session, command):
    judge(session, command, staff=True)


@pytest.mark.parametrize("setting,advice", [
    ('root_files = ["jin.toml"]', "ccjin run -- pytest"), ('jin = "2"', "make zone-test-one"),
    ("jin = 1", "make zone-test-one"),
])
def test_legacy_advice(session, setting, advice):
    session.ports.files.write_text(session.manifest, "[land]\n" + setting)
    judge(session, "ccjin run -- pytest", staff=True)
    with pytest.raises(Denied) as denied:
        judge(session, "pytest", staff=True)
    assert advice in str(denied.value)


@pytest.mark.parametrize("moot", [False, True])
def test_notice(session, moot):
    session.MOOT = moot
    notice = rule_text(session)
    assert "cjin prove" in notice and "ccjin" not in notice and "jin run" not in notice
