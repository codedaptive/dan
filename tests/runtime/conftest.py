"""In-memory runtime fixtures, selector helpers and independent hook fixtures."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from branch_cases import branch_team  # noqa: E402
from picks import picks  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    selector = os.environ.get("CODETEAM_RIT_SELECTOR", "")
    if not selector:
        return
    # pytest needs the test_ prefix, so without dropping it the selector could never start a word in a function name.
    keep = [picks(selector, item.nodeid) or picks(selector, item.name.removeprefix("test_")) for item in items]
    dropped = [item for item, kept in zip(items, keep) if not kept]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = [item for item, kept in zip(items, keep) if kept]
    config.get_terminal_writer().line(
        f"CODETEAM_RIT_SELECTOR={selector}: {len(items)} selected, {len(dropped)} deselected")


@pytest.fixture
def runtime_session(shared_files):
    """One isolated session. All state, time and process observations are in memory."""
    from dan.runtime.session import Session
    from dan.testing.runtime import runtime_ports

    ports = runtime_ports(shared_files)
    session = Session(ports)
    session.AUTO_MODE_ENVIRONMENT = session.launch_environment()
    session.MCP_FILE = ports.checkout / "mcp.json"
    session.ROLES_DIR = ports.checkout / "roles"
    session.CLAUDE_BIN = "/bin/claude"
    session.TMUX, session.TMUX_SOCKET = "tmux", "test"
    return session


@pytest.fixture
def branch_git(runtime_session):
    from dan.model.process import Result
    def install(local, heads, backup="", worktrees="", merge_base=None):
        calls = []
        responses = {
            ("worktree", "list", "--porcelain"): worktrees,
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"): local,
            ("ls-remote", "--heads", "origin"): heads,
            ("ls-remote", "origin", "refs/backup/*"): backup,
        }

        responses.update(merge_base or {})

        def run(request):
            argv = list(request.argv)
            calls.append(argv)
            args = tuple(argv[3:])
            if args not in responses:
                pytest.fail(f"unexpected git call: {argv}")
            return 0, Result(0, responses[args].encode())

        runtime_session.ports.proc.programs["git"] = run
        return calls

    return install


@pytest.fixture
def lab_roles(runtime_session):
    def team(lab):
        return SimpleNamespace(
            manifest="example.toml",
            lab=lab,
            base="main",
            integration="integration",
            m={"land": {"enabled": True, "v55": False}},
            guard="Kong",
            orc_name=lambda: "Orc",
            ledger=lambda name: Path("ledgers") / name,
            cmd=lambda name: f"codeteam {name}",
            root=Path("team"),
            assistants={},
            session_links={},
            tier_of=lambda name: None,
            scratchpad=lambda name: Path("scratch") / name,
            product="Example",
            title="Example",
            exchange="exchange",
            general="general",
            repo=Path("repo"),
            int_wt=lambda: Path("int"),
            ex_wt=lambda: Path("ex"),
            builder="Nagatha",
            spec_authors=lambda: ["Orc"],
            designers=lambda: [],
            assistant_channel=lambda name: f"ch-{name}",
            rulings=Path("rulings"),
            home=Path("home"),
            target="main",
            guard_per="land",
            backup=False,
            mirror_remote="",
        )

    return SimpleNamespace(cl=runtime_session, team=team)


@pytest.fixture
def render_team(lab_roles):
    assistants = {
        name: {"role": name} for name in
        ("backporter", "designer", "kong", "model-coordinator", "nagatha", "perkins", "unknown")
    }
    assistants["docs"] = {"agent": "docs"}

    def build(land):
        t = lab_roles.team(False)
        t.m = {"land": land}
        t.assistants, t.links, t.lane_specs = assistants, [], []
        t.batch, t.local_only, t.prefix, t.repo_name = 0, False, "lane/", "repo"
        t.staff = lambda: ["orc", *assistants]
        t.tier_of = lambda name: "design" if name == "orc" else None
        t.tiers = lambda: []
        t.tier_wt = lambda tier: t.repo
        t.tier_branch = lambda tier: t.base
        t.managed = lambda name: False
        t.assistant_home = lambda name: t.home / name
        t.assistant_cwd = lambda name: t.home / name
        t.assistant_links = lambda name: []
        t.lane_dir = lambda name: t.root / "workcrews" / name
        t.lane_channel = lambda name: t.root / "channels" / name
        t.lane_class_of = lambda name: ("", "", "coder")
        t.unit_wt = lambda name, feature: t.root / "unit" / name / feature
        return t

    return build


@pytest.fixture
def team(tmp_path, shared_files):
    """The team object the launch and session-env code reads, rooted in tmp_path with an empty manifest."""
    shared_files.ensure_folder(tmp_path / "launch")
    return SimpleNamespace(
        isolate=False, m={}, home=tmp_path, root=tmp_path,
        team_file=tmp_path / "team.json", manifest=tmp_path / "team.toml", env={},
        ledger=lambda n: tmp_path / "ledger" / n, compact_window_of=lambda n: None,
        effort_of=lambda n: None, lane_dir=lambda n: tmp_path, cmd=lambda v: f"codeteam {v}",
        expand=lambda v: v, scratchpad=lambda n: tmp_path / "scratch" / n, ex_wt=lambda: tmp_path,
    )


@pytest.fixture
def guard(monkeypatch, tmp_path):
    """A team-x home with lanes AKit and BKit and a fresh session for lane AKit on every call. Yields decide, mode_pretool, home, a (AKit's app folder),
    b (BKit's), outside, allow_file (team/guard-allow.toml, not created) and make_production(), which creates
    home/devlop/codeteam with an empty .git folder and returns it."""
    home = tmp_path.resolve()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_file = team / "team/team.json"
    team_file.parent.mkdir(parents=True)
    team_file.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    a = wt / "packages/kits/AKit/app"
    b = wt / "packages/kits/BKit/app"
    outside = home / "devlop/outside"
    for folder in (a, b, outside / "w", outside / "r/sub"):
        folder.mkdir(parents=True)
    (outside / "r/package.json").write_text("{}")
    monkeypatch.setenv("CODETEAM_ZONE", "packages/kits/AKit")
    monkeypatch.setenv("CODETEAM_SESSION", "AKit")
    monkeypatch.setenv("CODETEAM_SWT", str(wt))
    monkeypatch.setenv("CODETEAM_HOME", str(wt))
    from dan.hooks.zone_guard.decide import decide
    from dan.hooks.zone_guard.mode_pretool import mode_pretool

    def make_production():
        production = home / "devlop/codeteam"
        (production / ".git").mkdir(parents=True, exist_ok=True)
        return production

    def pretool(*args):
        ctx = guard_context(home)
        fixture.files = ctx.ports.files
        return mode_pretool(ctx, *args)

    fixture = SimpleNamespace(
        decide=lambda *args: decide(guard_context(home), *args),
        mode_pretool=pretool,
        home=home, a=a, b=b, outside=outside, allow_file=team / "team/guard-allow.toml",
        make_production=make_production,
    )
    yield fixture


@pytest.fixture
def shell_expansion(tmp_path):
    """Check fixture expansion independently of the guard, without running a shell."""
    def expand(pattern):
        from pathlib import PurePath

        from dan.testing.hooks import tree_inputs
        if "**" not in pattern:
            return tree_inputs(Path(pattern).parents[1])["ports"].files.glob(pattern)
        files = tree_inputs(tmp_path)["ports"].files
        return [str(PurePath(top) / name) for top, _, names in files.walk(tmp_path)
                for name in names if (PurePath(top) / name).full_match(pattern)]
    return expand


@pytest.fixture
def watch_transcript(tmp_path):
    """Build helper, child and session transcripts for watch-agent tests."""
    subagents = tmp_path / ".claude/projects/project/session/subagents"
    path = subagents / "agent-parent123.jsonl"
    t1, t2, t3 = (f"2026-01-01T00:00:0{n}.000Z" for n in (1, 2, 3))

    def record(kind, timestamp=t1, agent="parent123", **extra):
        return {"type": kind, "timestamp": timestamp, "agentId": agent, "isSidechain": True, **extra}

    def message(role, content, timestamp=t1, stop=None):
        msg = {"role": role, "content": content}
        if stop:
            msg["stop_reason"] = stop
        return record(role, timestamp, message=msg)

    def tool(name, inputs, timestamp=t1, tool_id="toolu_X"):
        return message("assistant", [{"type": "tool_use", "id": tool_id, "name": name, "input": inputs}],
                       timestamp, "tool_use")

    def result(text="done", timestamp=t2, tool_id="toolu_X"):
        return message("user", [{"type": "tool_result", "tool_use_id": tool_id, "content": text}], timestamp)

    def answer(timestamp=t3):
        return message("assistant", [{"type": "text", "text": "done"}], timestamp, "end_turn")

    def build(case, files):
        def save(file, text):
            files.ensure_folder(file.parent)
            files.write_text(file, text)

        def write(file, rows):
            save(file, "".join(json.dumps(row) + "\n" for row in rows))

        meta, session, child = {}, [], []
        command = tool("Bash", {"command": "echo hello"})
        ticket = "20261202-150344-abcdef"
        rows = [command]
        if case in ("handback", "finished-handback"):
            rows = [tool("SubagentHandback", {"message": "done"}, tool_id="toolu_H"),
                    result(tool_id="toolu_H")]
        elif case == "answer":
            rows = [answer()]
        elif case == "prompt-text":
            rows = [message("user", [{"type": "text", "text": "Use SubagentHandback when done"}])]
        elif case == "retry":
            rows = [command, result(), record("api-request", t3, params={"model": "claude-opus-5-5"})]
        elif case == "ticket":
            rows = [tool("Bash", {"command": f"zone-tool job wait {ticket}"})]
        elif case in ("child-retry", "child-answer"):
            rows = [tool("Agent", {"prompt": "work"}, tool_id="toolu_A")]
            if case == "child-answer":
                rows += [result(tool_id="toolu_A"), answer()]
                child = [tool("Bash", {"command": "make"})]
                child[0]["agentId"] = "child456"
            else:
                child = [record("api-request", t2, agent="child456", params={"model": "claude-opus-5-5"})]
        elif case in ("background", "background-completed", "background-notice"):
            output = tmp_path / "tasks" / "bopk012pa.output"
            save(output, f"QUEUED\nWAITING: zone-tool job wait {ticket}\n")
            rows = [tool("Bash", {"command": "make test", "run_in_background": True}),
                    result(f"Command running in background with ID: bopk012pa. Output is being written to: {output}"),
                    answer()]
            if case == "background-completed":
                rows.append(record("attachment", t3, attachment={"type": "queued_command", "prompt":
                    f"<task-notification>\n<task-id>bopk012pa</task-id>\n<tool-use-id>toolu_X</tool-use-id>\n"
                    f"<output-file>{output}</output-file>\n<status>completed</status>"}))
            if case == "background-notice":
                rows.insert(2, message("user", "[SYSTEM NOTIFICATION - NOT USER INPUT]\n<task-notification>\n"
                                       "<task-id>bopk012pa</task-id>\n<tool-use-id>toolu_X</tool-use-id>\n"
                                       "<status>completed</status>\n</task-notification>", t2))
        elif case in ("interrupt-list", "interrupt-text"):
            content = ([{"type": "text", "text": "[Request interrupted by user for tool use]"}]
                       if case == "interrupt-list" else "[Request interrupted by user]")
            rows = [message("user", content, t2)]
        elif case in ("taskstop", "taskstop-other"):
            target = "parent123" if case == "taskstop" else "other789"
            session = [tool("TaskStop", {"task_id": target}, t2, "toolu_S")]
        elif case in ("startup", "resume", "compact"):
            session = [record("attachment", t3, attachment={"type": "hook_success", "hookEvent": "SessionStart",
                       "hookName": f"SessionStart:{case}", "content": "started"})]
            rows = [message("user", [{"type": "text", "text": "hello"}])]
        elif case == "quiet":
            rows = [command, result()]
        if case in ("finished", "finished-handback"):
            meta["finished"] = True
        write(path, rows)
        save(path.with_name("agent-parent123.meta.json"), json.dumps(meta))
        write(subagents.parent.with_suffix(".jsonl"), session)
        if child:
            write(subagents / "agent-child456.jsonl", child)
            save(subagents / "agent-child456.meta.json", json.dumps({
                "agentType": "port-coder-1", "description": "work", "toolUseId": "toolu_A",
                "spawnDepth": 2, "parentAgentId": "parent123"}))
        return path

    return SimpleNamespace(build=build, path=path)


@pytest.fixture
def watch_agent(runtime_session):
    from dan.runtime.watch_agent import WatchAgent

    return WatchAgent(runtime_session.ports)



def guard_context(home):
    from dan.hooks.session import Session
    from dan.testing.hooks import tree_inputs

    ctx = Session(**tree_inputs(home, dict(os.environ)))
    ctx.stdout, ctx.stderr = sys.stdout, sys.stderr
    return ctx


@pytest.fixture
def session_for_guard():
    return guard_context


@pytest.fixture
def request_tree():
    from functools import partial

    from dan.hooks.session import Session
    from dan.hooks.zone_guard.main import main
    from dan.paths.walls import generated_crossing
    from dan.testing.hooks import hook_inputs
    from dan.testing.request import Request
    from dan.zone.workspace import generated_key

    tree = Request()
    tree.ports.generated_key = partial(generated_key, files=tree.ports.files)
    tree.ports.generated_crossing = generated_crossing

    def event(mode, payload):
        inputs = hook_inputs(tree.env, json.dumps(payload), cwd=payload.get("cwd", tree.work))
        inputs["ports"] = tree.ports
        ctx = Session(**inputs)
        try:
            status = main(ctx, mode)
        except SystemExit as stop:
            status = stop.code
        if tree.files.exists(ctx.LOG):
            assert "error_fail_open" not in tree.files.read_text(ctx.LOG)
        return SimpleNamespace(returncode=status or 0, stdout=ctx.stdout.getvalue(), stderr=ctx.stderr.getvalue())

    tree.event = event
    return tree


@pytest.fixture
def request_sweep(runtime_session, tmp_path):
    t = branch_team({"land": {"enabled": True, "v55": True}}, tmp_path / "repo")
    t.root = tmp_path
    t.backup = True
    t.repo_name = "repo"
    t.lane_dir = lambda name: tmp_path / "workcrews" / name
    path = tmp_path / "wo" / "z" / "item"
    calls = []

    def run(request):
        argv = list(request.argv)
        calls.append(argv)
        args = argv[3:]
        stdout = ""
        rc = 0
        if args == ["ls-remote", "origin", "refs/backup/*"]:
            stdout = "abc\trefs/backup/req/z/rwt-item\n"
        elif args == ["log", "--format=%H", "--grep=^Request: item$", "-1"]:
            stdout = "abc\n"
        elif args and args[0] == "rev-parse":
            rc = 1
        elif args[:2] == ["worktree", "remove"] and files.exists(path):
            files.remove_tree(path)
        return 0, Result(rc, stdout.encode())

    from dan.model.process import Result
    files = runtime_session.ports.files
    runtime_session.ports.proc.programs["git"] = run
    return t, path, calls


@pytest.fixture
def select_runtime_items():
    return pytest_collection_modifyitems


@pytest.fixture
def shallow_stack():
    """Reach a real Python recursion failure with a small command, then restore the caller's limit."""
    previous = sys.getrecursionlimit()
    try:
        sys.setrecursionlimit(180)
        yield
    finally:
        sys.setrecursionlimit(previous)
