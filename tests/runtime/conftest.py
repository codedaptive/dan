"""In-memory runtime fixtures, selector helpers and independent hook fixtures."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from branch_cases import branch_team  # noqa: E402
from picks import picks  # noqa: E402
from dan.model.env_prefix import env_prefix
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES

ROOT = Path(__file__).resolve().parents[2]


class UnreadableInput:
    def read(self, *args, **kwargs):
        raise AssertionError("stdin was read")

    def readline(self, *args, **kwargs):
        raise AssertionError("stdin was read")

    def isatty(self):
        return False


@pytest.fixture
def init_git_team(tmp_path, monkeypatch):
    from dan.program.session import open_session, runtime_ports

    for key in list(os.environ):
        if key.startswith((*INHERITED_PREFIXES, env_prefix(), "GIT_", "JJ_")):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    for key, value in {
        "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(sys, "stdin", UnreadableInput())
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], check=True, text=True,
                              capture_output=True).stdout.strip()

    def make(branch="develop", base="develop", extra=""):
        git("init", "-q", "-b", branch)
        git("commit", "-q", "--allow-empty", "-m", "initial")
        manifest = tmp_path / "team.toml"
        manifest.write_text(f'product = "p"\nrepo = {json.dumps(str(repo))}\nbase = "{base}"\n'
                            f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n{extra}'
                            '[[lanes]]\nname = "runtime"\npath = "runtime"\n'
                            '[land]\nenabled = true\nv55 = true\n')
        session = open_session(runtime_ports(), None)
        return session, session.Team(manifest)

    return home, git, make


@pytest.fixture
def mirror_team(init_git_team, tmp_path):
    _, git, make = init_git_team
    origin = tmp_path / "example.git"
    private = tmp_path / "example-backup.git"
    session, team = make(extra='mirror_remote = "backup"\n')
    for name, repo in (("origin", origin), ("backup", private)):
        subprocess.run(["git", "init", "--bare", "-q", str(repo)], check=True)
        git("remote", "add", name, str(repo))
    git("branch", "lane/cli")

    def refs(repo):
        output = subprocess.run(
            ["git", "-C", str(repo), "for-each-ref", "--format=%(refname) %(objectname)", "refs/backup/"],
            check=True, capture_output=True, text=True,
        ).stdout
        return dict(line.split() for line in output.splitlines())

    return session, team, git, origin, private, refs


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    name = env_name("CODETEAM_RIT_SELECTOR")
    selector = os.environ.get(name, "")
    if not selector:
        return
    keep = [picks(selector, item.nodeid) or picks(selector, item.name.removeprefix("test_")) for item in items]
    dropped = [item for item, kept in zip(items, keep) if not kept]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = [item for item, kept in zip(items, keep) if kept]
    config.get_terminal_writer().line(
        f"{name}={selector}: {len(items)} selected, {len(dropped)} deselected")


@pytest.fixture
def runtime_session(shared_files):
    """One isolated session. All state, time and process observations are in memory."""
    from dan.runtime.session import Session
    from dan.testing.runtime import runtime_ports

    ports = runtime_ports(shared_files)
    ports.files.ensure_folder(Path("/mirror"))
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
            ("remote", "get-url", "origin"): "url",
            ("ls-remote", "--heads", "origin"): heads,
            ("ls-remote", "/mirror", "refs/backup/*"): backup,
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
def team(tmp_path, shared_files):
    """The team object the launch and session-env code reads, rooted in tmp_path with an empty manifest."""
    shared_files.ensure_folder(tmp_path / "launch")
    ns = SimpleNamespace(
        lab=False, isolate=False, m={}, home=tmp_path, root=tmp_path,
        team_file=tmp_path / "team.json", manifest=tmp_path / "team.toml", env={},
        ledger=lambda n: tmp_path / "ledger" / n, compact_window_of=lambda n: None,
        effort_of=lambda n: None, lane_dir=lambda n: tmp_path, cmd=lambda v: f"codeteam {v}",
        expand=lambda v: v, scratchpad=lambda n: tmp_path / "scratch" / n, ex_wt=lambda: tmp_path,
    )
    ns.lane_exchange = lambda: None if ns.lab else ns.ex_wt()
    return ns


@pytest.fixture
def guard(monkeypatch, tmp_path):
    """A team-x home with lanes AKit and BKit and a fresh session for lane AKit on every call. Yields decide, mode_pretool, home, a (AKit's app folder),
    b (BKit's), outside, allow_file (team/guard-allow.toml, not created) and make_production(), which creates
    home/devlop/codeteam with an empty .git folder and returns it."""
    home = tmp_path.resolve()
    for key in list(os.environ):
        if key.startswith((*INHERITED_PREFIXES, env_prefix(), "GIT_")):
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
    monkeypatch.setenv(env_name("CODETEAM_ZONE"), "packages/kits/AKit")
    monkeypatch.setenv(env_name("CODETEAM_SESSION"), "AKit")
    monkeypatch.setenv(env_name("CODETEAM_SWT"), str(wt))
    monkeypatch.setenv(env_name("CODETEAM_HOME"), str(wt))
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
    t.mirror_remote = "/mirror"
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
        if args == ["ls-remote", "/mirror", "refs/backup/*"]:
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
def cmd_sweep_team(runtime_session, request_sweep):
    from dan.model.process import Result

    t, _, calls = request_sweep
    files = runtime_session.ports.files
    t.home = t.root / "team"
    t.team_file = t.home / "team.json"
    t.sessions_file = t.home / "sessions.json"
    t.assistants = []
    t.scratchpad = lambda name: t.home / "scratchpad" / name
    files.ensure_folder(t.home / "v2")
    files.write_text(t.team_file, json.dumps({"lanes": {"z": {}}}))
    files.write_text(t.home / "v2" / "up", "")
    trees = [t.root / ".claude" / "worktrees" / name for name in ("agent-a123", "item-b")]
    for tree in trees:
        files.ensure_folder(tree)
    runtime_session.ports.state.cwds = []

    def git(request):
        argv = list(request.argv)
        calls.append(argv)
        args = argv[3:]
        out = ""
        rc = 0
        if args == ["worktree", "list", "--porcelain"]:
            out = "".join(f"worktree {tree}\nHEAD abc\nbranch refs/heads/{tree.name}\n\n"
                          for tree in trees if files.is_dir(tree))
        elif args == ["log", "HEAD", "--since=60.days", "--format=%(trailers:key=Worktree,valueonly)"]:
            out = "agent-a123\nitem-b\n"
        elif args[:2] == ["worktree", "remove"]:
            files.remove_tree(args[2])
        elif args[:1] == ["rev-parse"]:
            rc = 1
        return 0, Result(rc, out.encode())

    runtime_session.ports.proc.programs["git"] = git
    return t, trees, calls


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


def _assert_make_with_lead(lines):
    walls = next(line for line in lines if "every agent you start" in line)
    assert "on the lead's granted turn" in walls
    assert "normally through its test-runner" in walls
    assert "never run tests or checks of their own" in walls
    for line in lines:
        if re.search(r"make zone-(test-one|check|test(?![-\w]))", line):
            assert "the lead" in line.lower()
            assert "test-runner" in line
            assert not re.search(r"(writer|coder)s? (may|can|also|will|run|start)", line)


@pytest.fixture
def assert_make_with_lead():
    return _assert_make_with_lead
