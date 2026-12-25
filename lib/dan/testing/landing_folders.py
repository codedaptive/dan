"""Folder tests share one in-memory file store, command table and timeline per case."""
import sys
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.launchd import FakeLaunchctl
from dan.fakes.proc import FakeProc
from dan.fakes.wuji import FakeWuji
from dan.model.process import Result


def refuse(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def install_make(ports):
    ports.bin_dir = Path("/repo/bin")
    ports.child_env = dict

    def make(call):
        zone_mk = getattr(ports, "here", Path("/repo/bin")).parent / "zone" / "zone.mk"
        if {"clean", "zone-clean"} & set(call.argv) and ports.files.exists(zone_mk):
            for line in ports.files.read_text(zone_mk).splitlines():
                name, sep, words = line.partition("?=")
                if sep and name.strip() == "CLEAN_DIRS":
                    for name in words.split():
                        path = Path(call.cwd) / name
                        if ports.files.is_dir(path):
                            ports.files.remove_tree(path)
        return 0, Result(0)
    ports.proc.programs["make"] = make


def literal_git_program(history):
    """The git program behind literal_git, answered from the in-memory history. It refuses a call without
    GIT_LITERAL_PATHSPECS=1."""
    def git(call):
        assert call.env.get("GIT_LITERAL_PATHSPECS") == "1", call.argv
        _, _, tree, verb, *words = call.argv
        paths = tuple(words[words.index("--") + 1:])
        output = b""
        if verb == "diff":
            output = history.patch(tree, "HEAD", paths=paths, binary=True)
        elif verb == "ls-files":
            output = "".join(f"{path}\0" for path in history.files(tree, untracked=True, paths=paths)).encode()
        elif verb == "restore":
            history.restore(tree, paths)
        elif verb == "clean":
            history.clean(tree, paths)
        else:
            raise AssertionError(call.argv)
        return 0, Result(0, output)
    return git


def folder_case(*roots, pid=101, home=Path("/home/test"), **services):
    clock = FakeClock(100)
    files = FakeFiles(*roots, clock=clock)
    proc = FakeProc(clock, files=files)
    proc.programs["lsof"] = lambda call: (0, Result(0, b""))
    ports = SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, clock=clock, files=files, proc=proc,
                            git_history=FakeGit(clock, files=files), history=SimpleNamespace(wuji=FakeWuji(clock)), env={}, die=refuse,
                            GATE=3, CONFLICT=2, pid=pid, home=home, **services)
    install_make(ports)
    return ports


def memory():
    clock = FakeClock()
    files = FakeFiles("/repo", "/repo/bin", "/repo/zone", "/tree", "/gitdir", clock=clock)
    proc = FakeProc(clock, files=files)
    launchd = FakeLaunchctl(clock)
    launchd.files = files
    return SimpleNamespace(
        files=files,
        clock=clock,
        proc=proc,
        launchd=launchd,
        uid=501,
        here=Path("/repo/bin"),
        python="/bin/python",
        environment=dict,
        emit=print,
        stderr=lambda: sys.stderr,
    )


def scope_team(selector=None):
    values = {"rit_selector": selector}
    return SimpleNamespace(
        zones={"owner": ["src", "tests/unit/land-*.py"], "caller": ["caller"], "other": ["other"]},
        m={
            "lanes": [
                {"name": "owner", "path": "src"},
                {"name": "caller", "path": "caller"},
                {"name": "other", "path": "other"},
            ]
        },
        cfg={},
        c=lambda key, default=None: values.get(key, default),
    )
