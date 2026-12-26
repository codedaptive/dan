# codechi:test zit
"""Exact decisions and both output streams of the pre-move shell cases at 2c57c60e3."""
import json
import time
from importlib import import_module
from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.hooks.session import Session
from dan.hooks.zone_guard.main import main
from dan.hooks.zone_guard.memory_file_refusal import memory_file_refusal
from dan.model.team_memory_error import TeamMemoryError
from dan.testing.hooks import decision_rows, hook_inputs, populate


def cases(pattern="*.json"):
    for name, setup, row in decision_rows(pattern):
        yield pytest.param(setup, row, id=name)


@pytest.mark.parametrize("setup,row", list(cases()))
def test_zone_decision(setup, row):
    ctx = Session(**hook_inputs(
        setup["env"], json.dumps(row["event"]), memory_grants=setup.get("memory_grants", []), seats=setup.get("seats", []),
        files=FakeFiles(clock=FakeClock(), home=Path((setup["env"] or {}).get("HOME", "/home"))),
    ))
    files, git = ctx.ports.files, ctx.ports.git
    ctx.ports.clock.sleep(123)
    populate(files, setup["folders"], setup["files"], setup["links"])
    for repo, tracked in setup["tracked"].items():
        files.ensure_folder(Path(repo) / ".git")
        git.init(repo)
        git.working(repo).index.update({name: b"" for name in tracked})
    for key, value in row.get("git_config", {}).items():
        git.set_config(row["event"]["cwd"], key, value)
    status = 0
    try:
        main(ctx, row["mode"])
    except SystemExit as error:
        status = error.code
    clock = time.strftime("%H:%M", time.localtime(ctx.ports.clock.now()))
    assert (status, ctx.stdout.getvalue(), ctx.stderr.getvalue()) == (
        row["exit"], row["stdout"].replace("{clock}", clock), row["stderr"])
    if row["mode"] == "context":
        state = json.loads(files.read_text(ctx.CONTEXT_STATE))
        assert state == {"session": row["event"]["session_id"], "prompted": 123.0, "at": 150000}
    if files.exists(ctx.LOG):
        assert "error_fail_open" not in files.read_text(ctx.LOG)


@pytest.mark.parametrize("pattern,paths,expected", [
    pytest.param(
        "/home/devlop/team-y/**/*.md",
        ["/home/devlop/team-y/team/ledger/a.md", "/home/devlop/team-y/team/ledger/b.md"],
        (2, "", "Zone guard: reading `/home/devlop/team-y/**/*.md`: matches more than 1 files\n"),
        id="team-tree-no-word",
    ),
])
def test_memory_read_glob_cap(monkeypatch, pattern, paths, expected):
    monkeypatch.setattr(import_module("dan.hooks.words.glob_matches"), "GLOB_CAP", 1)
    manifest = "/home/devlop/team-x/team/manifest.toml"
    event = {"tool_name": "Bash", "tool_input": {"command": f"cat {pattern}"}, "cwd": "/home"}
    ctx = Session(**hook_inputs({
        "HOME": "/home", "CODETEAM_HOME": "/dan", "CODETEAM_MANIFEST": manifest,
        "CODETEAM_SESSION": "skippy", "CLAUDE_CODE_TMPDIR": "/home/devlop/team-x/design/Skippy/scratchpad",
    }, json.dumps(event)))
    populate(ctx.ports.files, [], {
        manifest: 'product = "x"\nworktree_root = "/home/devlop/team-x"\n',
        **{path: "content\n" for path in paths},
    }, {})
    status = 0
    try:
        main(ctx, "pretool")
    except SystemExit as error:
        status = error.code
    assert (status, ctx.stdout.getvalue(), ctx.stderr.getvalue()) == expected


@pytest.mark.parametrize("lane", [False, True], ids=["packages", "lane"])
@pytest.mark.parametrize("failure", [RuntimeError("store down"), TeamMemoryError("store down")],
                         ids=["runtime-error", "team-memory-error"])
def test_memory_tool_check_raises(lane, failure):
    def unavailable(*args, **kwargs):
        raise failure

    manifest = "/home/devlop/team-x/team/manifest.toml"
    worktree = "/home/devlop/team-x/workcrews/hooks/repo-hooks"
    env = {
        "HOME": "/home", "CODETEAM_HOME": "/dan", "CODETEAM_MANIFEST": manifest,
        "CODETEAM_SESSION": "hooks" if lane else "skippy",
    }
    if lane:
        env.update(CODETEAM_SWT=worktree, CODETEAM_ZONE="packages/hooks")
    event = {"tool_name": "mcp__moot_repo__moot_memory_search", "tool_input": {}, "cwd": worktree if lane else "/home"}
    ctx = Session(**hook_inputs(env, json.dumps(event)))
    populate(ctx.ports.files, [f"{worktree}/.git"] if lane else [], {
        manifest: 'product = "x"\nworktree_root = "/home/devlop/team-x"\n',
        "/home/devlop/team-x/team/team.json": '{"lanes":{"hooks":{"path":"packages/hooks"}}}\n',
    }, {})
    ctx.ports.memory_check = unavailable
    with pytest.raises(SystemExit) as error:
        main(ctx, "pretool")
    assert error.value.code == 2
    assert ctx.stdout.getvalue() == ""
    assert ctx.stderr.getvalue() == (
        "Zone guard: `mcp__moot_repo__moot_memory_search` is a MOOT repo tool (read): "
        "the memory check failed: store down (herdr-core §10.8.3)\n"
    )


@pytest.mark.parametrize("seats,lookup_raises,expected", [
    pytest.param(
        [{"key": "hooks", "display": "Hooks", "home": "/home/devlop/team-x/workcrews/hooks"}], True,
        "`/home/devlop/team-x/workcrews/hooks/ledger/reports/handoff.md` is an old handoff file, "
        "and no seat of this team has `hooks` as its home, so the zone guard refuses it (herdr-core §10.8.3)",
        id="lookup-raises",
    ),
    pytest.param(
        [], False,
        "`/home/devlop/team-x/workcrews/hooks/ledger/reports/handoff.md` is an old handoff file, "
        "and no seat of this team has `hooks` as its home, so the zone guard refuses it (herdr-core §10.8.3)",
        id="no-seat",
    ),
    pytest.param(
        [{"key": "hooks", "display": "Hooks", "home": None}], False,
        "`/home/devlop/team-x/workcrews/hooks/ledger/reports/handoff.md` is an old handoff file, "
        "and no seat of this team has `hooks` as its home, so the zone guard refuses it (herdr-core §10.8.3)",
        id="no-home",
    ),
    pytest.param(
        [{"key": "hooks", "display": "Hooks", "home": "/home/devlop/team-X/WorkCrews/Hooks"}], False, None,
        id="home-different-case",
    ),
])
def test_old_handoff_seat(seats, lookup_raises, expected):
    class UnavailableTeam:
        def session(self, name: str):
            raise RuntimeError("team lookup failed")

    manifest = "/home/devlop/team-x/team/manifest.toml"
    ctx = Session(**hook_inputs({
        "HOME": "/home",
        "CODETEAM_HOME": "/dan",
        "CODETEAM_MANIFEST": manifest,
        "CODETEAM_SESSION": "skippy",
        "CLAUDE_CODE_TMPDIR": "/home/devlop/team-x/design/Skippy/scratchpad",
    }, memory_grants=["repo handoff read target=hooks"], seats=seats))
    populate(ctx.ports.files, [], {manifest: 'product = "x"\nworktree_root = "/home/devlop/team-x"\n'}, {})
    if lookup_raises:
        ctx.ports.team = UnavailableTeam()
    path = "/home/devlop/team-x/workcrews/hooks/ledger/reports/handoff.md"
    assert memory_file_refusal(ctx, path, "read") == expected


@pytest.mark.parametrize("manifest_text,expected", [
    pytest.param('product = "x"\nworktree_root = "/home/devlop/team-x"\n', None, id="explicit-root"),
    pytest.param('product = "x"\nworktree_root = ""\n', None, id="empty-root-default"),
])
def test_memory_file_refusal_team_ledger(manifest_text, expected):
    manifest = "/home/devlop/team-x/team/x.toml"
    ctx = Session(**hook_inputs({
        "HOME": "/home",
        "CODETEAM_HOME": "/dan",
        "CODETEAM_MANIFEST": manifest,
        "CODETEAM_SESSION": "skippy",
        "CLAUDE_CODE_TMPDIR": "/home/devlop/team-x/design/Skippy/scratchpad",
    }))
    populate(ctx.ports.files, [], {manifest: manifest_text}, {})
    assert memory_file_refusal(ctx, "/home/devlop/team-x/team/ledger/notes.md", "read") == expected
