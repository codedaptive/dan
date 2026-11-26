"""Shared setup for root interface tests; no live team is used.

Over 150 lines intentionally: this folder has one setup file for its distinct
real hook/process/repository fixtures; the test files contain cases only.
"""

import contextlib
from contextlib import contextmanager
import inspect
import fcntl
import importlib.machinery
import importlib.util
import io
import json
import os
import plistlib
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def cargo_folders():
    sys.path.insert(0, str(ROOT / "share"))
    from codeteam_cargo_folders import cargo_package_folders

    return cargo_package_folders


@pytest.fixture
def write_manifest():
    def write(workspace, folder, text):
        directory = workspace / folder
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "Cargo.toml").write_text(text)

    return write


@pytest.fixture
def harness_decide(tmp_path):
    seed = tmp_path / "seed"
    (seed / "codeteam" / "teams").mkdir(parents=True)
    (seed / "home").mkdir()
    (seed / "team-moot").mkdir()
    case = 0

    def decide(command, cwd=None):
        nonlocal case
        case += 1
        folder = tmp_path / str(case)
        shutil.copytree(seed, folder)
        home = folder / "codeteam"
        outside = folder / "outside"
        outside.mkdir()
        manifest = home / "teams" / "moot.toml"
        manifest.write_text(f'product = "moot"\nworktree_root = "{folder / "team-moot"}"\n')

        def expand(value):
            return value.replace("{CT}", str(home)).replace("{OUT}", str(outside)).replace("{M}", str(manifest))

        env = {key: value for key, value in os.environ.items() if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        env.update(HOME=str(folder / "home"), CODETEAM_MANIFEST=str(manifest), CODETEAM_HOME=str(home))
        result = subprocess.run(
            [sys.executable, str(ROOT / "share/claude-hooks/harness-guard.py")],
            input=json.dumps(
                {
                    "tool_name": "Bash",
                    "tool_input": {"command": expand(command)},
                    "cwd": expand(cwd) if cwd else str(folder),
                }
            ),
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        return "deny" if '"deny"' in result.stdout else "allow"

    return decide


def load_script(name, relative):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / relative))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


@pytest.fixture
def print_done():
    return load_script("zone_tool_print_done_build", "bin/zone-tool").print_done


@pytest.fixture
def print_job(tmp_path):
    def prepare(record, answered):
        path = tmp_path / "record.json"
        if record == "unreadable":
            path.mkdir()
        elif record == "invalid_json":
            path.write_text("{")
        elif record == "no_field":
            path.write_text(json.dumps({"result": "PASS"}))
        elif record == "nonnumeric":
            path.write_text(json.dumps({"build_seconds": "12"}))
        elif record != "missing":
            path.write_text(json.dumps({"build_seconds": record}))
        return {
            "ticket": "job-1",
            "submitted": 100.0,
            "started": 400.4,
            "finished": 402.0,
            "exit": 0,
            "result": "PASS",
            "record": str(path),
            "answered": answered,
        }

    return prepare


@pytest.fixture
def stop_hook(tmp_path):
    home = tmp_path / "ct"
    (home / "run/ctx").mkdir(parents=True)
    (home / "teams").mkdir()
    (home / "teams/tessera.toml").write_text('product = "tessera"\n')
    called = tmp_path / "called"
    fake = tmp_path / "codeteam2"
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$*" > "$FIXTURE_CALLED"\n')
    fake.chmod(0o755)

    def record(kind, text):
        content = text if kind == "user" else [{"type": "text", "text": text}]
        return json.dumps({"type": kind, "message": {"content": content}}) + "\n"

    transcript = tmp_path / "t.jsonl"
    transcript.write_text(record("user", "[codeteam] #1 REQUEST") + record("assistant", "Writing the handoff now."))

    def run(late_reply, state, given):
        state_path = home / "run/ctx/tessera-Kong.json"
        state_path.write_text(json.dumps(dict(state, session="s-1")))
        reply = record("assistant", "Filed.\n\nReady. Run /compact now.")
        if late_reply is None:
            with transcript.open("a") as stream:
                stream.write(reply)

        def write_late():
            time.sleep(late_reply)
            with transcript.open("a") as stream:
                stream.write(reply)

        writer = threading.Thread(target=write_late) if late_reply is not None else None
        env = {key: value for key, value in os.environ.items() if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        env.update(
            HOME=str(tmp_path),
            CODETEAM_SESSION="Kong",
            CODETEAM_HOME=str(home),
            CODETEAM_MANIFEST=str(home / "teams/tessera.toml"),
            CODETEAM_BIN=str(fake),
            FIXTURE_CALLED=str(called),
        )
        stdin = {"transcript_path": str(transcript), "session_id": "s-1", "stop_hook_active": False}
        if given is not None:
            stdin["last_assistant_message"] = given
        if writer:
            writer.start()
        ours, hooks = socket.socketpair()
        with ours:
            ours.sendall(json.dumps(stdin).encode())
            ours.shutdown(socket.SHUT_WR)
            with hooks:
                subprocess.run(
                    [sys.executable, str(ROOT / "share/claude-hooks/zone-guard.py"), "stop"],
                    stdin=hooks,
                    capture_output=True,
                    env=env,
                    timeout=30,
                )
            while ours.recv(4096):
                pass
        if writer:
            writer.join()
        return called.exists(), json.loads(state_path.read_text())

    return run


@pytest.fixture
def unscoped_case(tmp_path):
    sys.path.insert(0, str(ROOT / "share"))
    from codeteam_unscoped_reach import unscoped_reach

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(tmp_path), *args], check=True, text=True, capture_output=True
        ).stdout.strip()

    def commit(message):
        git("add", "-A")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", message)
        return git("rev-parse", "HEAD")

    def lock(a_deps, c_deps):
        entry = '[[package]]\nname = "{}"\nversion = "1.0.0"\ndependencies = [{}]\n'
        return "version = 3\n\n" + "\n".join(
            entry.format(n, ", ".join(f'"{d}"' for d in deps))
            for n, deps in (("a", a_deps), ("b", ["a"]), ("c", c_deps), ("d", []))
        )

    def owners(folder):
        return {"crates/a": {"za"}, "crates/b": {"zb"}}.get(folder, set())

    git("init", "-q")
    (tmp_path / "Cargo.toml").write_text('[workspace]\nmembers = ["crates/*"]\n')
    for name in "abcd":
        folder = tmp_path / "crates" / name
        folder.mkdir(parents=True)
        (folder / "Cargo.toml").write_text(f'[package]\nname = "{name}"\nversion = "1.0.0"\n')
    (tmp_path / "Cargo.lock").write_text(lock([], []))
    first = commit("workspace")
    (tmp_path / "Cargo.lock").write_text(lock(["d"], []))
    second = commit("a gains d")
    (tmp_path / "Cargo.lock").write_text(lock(["d"], ["d"]))
    tip = commit("c gains d")
    refs = {"first": first, "second": second, "tip": tip, None: None}

    def query(path, base, current):
        git("checkout", "-q", refs[current])
        return unscoped_reach(tmp_path, path, refs[base], (".md",), owners)

    return query


def _land_module(name, source, tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", stderr="", returncode=0)):
        return load_script(name, source)


def _land_team(cl, root, sections, *, observe_notices=True):
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "sample.toml"
    manifest.write_text(
        f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n' + sections + '[land]\norchestrator = "Skippy"\n'
    )
    team = cl.Team(str(manifest))
    if observe_notices:
        team.notify = Mock()
    return team


@pytest.fixture
def land(tmp_path, monkeypatch):
    return _land_module("cl_root_rit", "bin/codeteam-land", tmp_path, monkeypatch)


@pytest.fixture
def stopped_land(land, tmp_path):
    land.v54_unmoved = Mock(return_value=False)
    team = Mock()
    team.cfg, team.m = {}, {"env": {}}
    team.c.side_effect = lambda key, default: team.cfg.get(key, default)
    team.zones = {"A": ["a", "shared"], "B": ["b", "shared"]}
    team.root, team.repo = Path("/team"), Path("/repo")
    team.integration, team.landing, team.lab = "integration", "landing", False
    team.manifest, team.dir = Path("/team.toml"), tmp_path / "team"
    for name in ("queue", "reviews", "wo"):
        (team.dir / name).mkdir(parents=True)
    return land, team


@pytest.fixture
def interface_callers(land, tmp_path):
    env = dict(
        os.environ,
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@t",
        GIT_AUTHOR_DATE="2001-01-01T00:00:00Z",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@t",
        GIT_COMMITTER_DATE="2001-01-01T00:00:00Z",
        CODETEAM_LAND_TOOL="1",
    )
    tree = tmp_path / "repo"
    tree.mkdir()

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=tree, env=env, check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init", "-q", "-b", "main")
    (tree / "base").write_text("base\n")
    git("add", "base")
    git("commit", "-qm", "base")
    git("branch", "integration")
    git("branch", "landing")
    (tree / "A").mkdir()
    (tree / "A/own.rs").write_text("pub fn own() {}\n")
    git("add", "A/own.rs")
    git("commit", "-qm", "own")
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'repo = "{tree}"\nworktree_root = "{tmp_path / "team"}"\n'
        '[[lanes]]\nname = "A"\npath = "A"\n'
        '[[lanes]]\nname = "B"\npath = "B"\n[land]\n'
    )
    team = land.Team(manifest)
    blast = {
        "changed": [{"path": "A/own.rs", "hunks": [{"lines": [{"n": 1, "sign": "+"}]}]}],
        "seeds": [{"kind": "function", "name": "own", "path": "A/own.rs", "span": "L1-L1"}],
    }

    def query(truncated):
        callers = {
            "callers": [{"path": "B/caller.rs"}],
            "total": 300 if truncated else 1,
            "limit": 10000,
            "truncated": truncated,
            "definitions": [{"callers": [{"path": "B/caller.rs"}], "total": 1, "limit": 10000, "truncated": False}],
        }
        log, cg = tmp_path / "argv", tmp_path / "fake-codegraph"
        cg.write_text(
            "#!/bin/sh\nif [ \"$1\" = blast ]; then\n  printf '%s\\n' "
            + shlex.quote(json.dumps(blast))
            + "\nelse\n  printf '%s\\n' \"$@\" > "
            + shlex.quote(str(log))
            + "\n  printf '%s\\n' "
            + shlex.quote(json.dumps(callers))
            + "\nfi\n"
        )
        cg.chmod(0o755)
        rec = {"tree": str(tree), "zone": "A"}
        with patch.object(land, "CG", str(cg)):
            found = land.interface_changes(team, rec)
        return found, rec, log.read_text().splitlines()

    return query


@pytest.fixture
def interface_api():
    sys.path.insert(0, str(ROOT / "scripts"))
    from interface.extract import extract
    from interface.render import render
    from interface_check import main

    return SimpleNamespace(extract=extract, render=render, main=main)


@pytest.fixture
def interface_repo(tmp_path):
    repo, teams_root, launchd_dir = tmp_path / "repo", tmp_path / "teams-root", tmp_path / "launchd"
    docs = repo / "docs/interfaces"
    manifest = {
        "lanes": [
            {"name": "a", "path": ".", "owns": ["bin/tool", "share/libmod.py", "share/zone.py", "share/team.py"]},
            {"name": "b", "path": "consumer", "owns": []},
        ]
    }
    sources = {
        "bin/tool": (
            "import argparse\nimport os\n"
            "parser = argparse.ArgumentParser()\n"
            "parser.add_argument('--verbose')\n"
            "parser.add_argument('target')\n"
            "sub = parser.add_subparsers()\n"
            "sync = sub.add_parser('sync')\n"
            "sync.add_argument('--dry-run')\n"
            "state = 'state.json'\n"
            "home = os.getenv('CT_HOME')\n"
            "env = {}\n"
            "limit = env.get('CODETEAM_LIMIT')\n"
            "stored = env['CODETEAM_STORE']\n"
            "WINDOW_ENV = 'CODETEAM_WINDOW'\n"
            "cfg = {}\n"
            "mode = cfg.get('mode')\n"
            "def render(): pass\ndef sync_all(): pass\ndef status(): pass\ndef plan(): pass\n"
        ),
        "consumer/bin/helper": (
            "import argparse\n"
            "def main():\n"
            "    parser = argparse.ArgumentParser()\n"
            "    sub = parser.add_subparsers()\n"
            "    def p(name):\n"
            "        sp = sub.add_parser(name)\n"
            "        sp.add_argument('manifest')\n"
            "        return sp\n"
            "    sp = p('up')\n"
            "    sp.add_argument('--resume', action='store_true')\n"
            "    p('status')\n"
            "    for name in ('watch', 'await'):\n"
            "        sp = p(name)\n"
            "        sp.add_argument('--now')\n"
        ),
        "consumer/bin/dispatch": (
            "def cmd_test_one(): pass\n"
            "def cmd_job(): pass\n"
            "def cmd_job_submit(): pass\n"
            "COMMANDS = {'test-one': cmd_test_one, 'job': cmd_job}\n"
            "JOB_VERBS = {'submit': cmd_job_submit}\n"
        ),
        "share/libmod.py": "def helper(): pass\ndef other(): pass\n",
        "share/zone.py": "",
        "share/team.py": "",
        "consumer/user.py": (
            "from pathlib import Path\nimport importlib.util\n"
            "from libmod import helper\nimport libmod\n"
            "ROOT = Path(__file__).parent.parent\n"
            "def load(path):\n"
            "    spec = importlib.util.spec_from_file_location('tool', path)\n"
            "    return importlib.util.module_from_spec(spec)\n"
            "v1 = load(ROOT / 'bin' / 'tool')\n"
            "libmod.other()\nv1.render()\n"
        ),
        "consumer/pkg/__init__.py": "from .load_tool import v1\n",
        "consumer/pkg/load_tool.py": (
            "import importlib.machinery\nimport importlib.util\nfrom pathlib import Path\n"
            "def load_tool():\n"
            "    loader = importlib.machinery.SourceFileLoader('tool', str(Path('bin') / 'tool'))\n"
            "    return importlib.util.module_from_spec(importlib.util.spec_from_loader('tool', loader))\n"
            "v1 = load_tool()\n"
        ),
        "consumer/pkg/use.py": "from .load_tool import v1\nv1.sync_all()\n",
        "bin/ns/__init__.py": "",
        "bin/ns/shared/__init__.py": "",
        "bin/ns/shared/load_tool.py": (
            "def tool_mod():\n"
            "    loader = importlib.machinery.SourceFileLoader('tool', str(HERE / 'tool'))\n"
            "    return importlib.util.module_from_spec(importlib.util.spec_from_loader('tool', loader))\n"
        ),
        "bin/ns/q/__init__.py": "",
        "bin/ns/q/use.py": "def run():\n    zt = tool_mod()\n    return zt.plan()\n",
        "consumer/pkg/sub/deep.py": "from .. import v1 as tool\ntool.status()\n",
        "zone/zone.mk": "TOOL = share/zone.py\n",
        "teams/mortar.toml": 'command = "share/team.py"\n',
    }
    for name, text in sources.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    hook = teams_root / "team-x/w/.claude/settings.json"
    hook.parent.mkdir(parents=True)
    hook.write_text(json.dumps({"hooks": {"PreToolUse": [{"hooks": [{"command": str(repo / "share/libmod.py")}]}]}}))
    launchd_dir.mkdir()
    with (launchd_dir / "tool.plist").open("wb") as stream:
        plistlib.dump({"ProgramArguments": [str(repo / "bin/tool")]}, stream)
    manifest_path = repo / "manifest.toml"
    manifest_path.write_text(
        '[[lanes]]\nname = "a"\npath = "."\n'
        'owns = ["bin/tool", "share/libmod.py", "share/zone.py", "share/team.py"]\n'
        '[[lanes]]\nname = "b"\npath = "consumer"\nowns = []\n'
    )
    docs.mkdir(parents=True)
    return repo, manifest, list(sources), teams_root, launchd_dir, manifest_path, docs


@pytest.fixture
def write_files(tmp_path):
    def write(files):
        for relative, text in files.items():
            path = tmp_path / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return tmp_path

    return write


@pytest.fixture
def nested_crate():
    sys.path.insert(0, str(ROOT / "share"))
    from codeteam_nested_crate import nested_crate_root

    return nested_crate_root


@pytest.fixture
def reaching_select(write_files):
    sys.path.insert(0, str(ROOT / "share"))
    from codeteam_reaching_tests import reaching_tests

    workspace = write_files(
        {
            "tests/integration/a.py": "import middle\n",
            "tests/integration/b.sh": "echo other.py\n",
            "tests/integration/unnamed.py": "print('independent')\n",
            "tests/integration/boundary.py": "data/anchor.dat xother.py other.py.bak\n",
            "tests/integration/conftest.py": "# configuration\n",
            "tests/integration/helpers/helper.py": "# helper\n",
            "lib/middle.py": "open('lib/leaf.dat')\n",
            "lib/leaf.dat": "leaf\n",
            "lib/other.py": "pass\n",
            "data/unreferenced.bin": "data\n",
            "data/anchor.dat": "anchor\n",
            "docs/guide.md": "guide\n",
        }
    )
    subprocess.run(["git", "-C", str(workspace), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(workspace), "add", "."], check=True)

    def select(*files):
        return reaching_tests(workspace, "tests/integration", list(files), (".md",))

    return select


@pytest.fixture
def owners_check(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    from owners_check import main

    manifests = {
        "matrix": (
            'orchestrator_owns = ["orchestrator", "shared"]\n'
            '[[lanes]]\nname = "zeta"\npath = "/v2/"\nowns = ["/pkg/", "/shared/", "single.py"]\n'
            '[[lanes]]\nname = "alpha"\npath = "."\nowns = ["pkg/deep/*.py", "bin/land_v55/[!s]*"]\n'
            '[[lanes]]\nname = "empty"\npath = ""\nowns = []\n'
        ),
        "cli": (
            'orchestrator_owns = ["orchestrator"]\n'
            '[[lanes]]\nname = "zeta"\npath = "v2"\nowns = ["pkg", "solo.py"]\n'
            '[[lanes]]\nname = "alpha"\npath = "."\nowns = ["pkg/deep/*.py"]\n'
        ),
    }

    def run(kind, files):
        manifest = tmp_path / "team.toml"
        manifest.write_text(manifests[kind])
        return main(["--manifest", str(manifest), "--repo", str(tmp_path)], files=files)

    return run


class _NoticeTokens:
    """Match actionable fields, preserving ranked steps but not incidental prose."""

    def __init__(self, *parts, absent=(), ordered=()):
        self.parts, self.absent, self.ordered = parts, absent, ordered

    def __eq__(self, actual):
        if not isinstance(actual, str):
            return False
        positions = [actual.find(part) for part in self.ordered]
        expected_ids = {part for part in self.parts if re.fullmatch(r"slow#\d+", part)}
        actual_ids = set(re.findall(r"(?<!\w)slow#\d+(?!\w)", actual))
        return (
            all(re.search(r"(?<!\w)" + re.escape(part) + r"(?!\w)", actual) for part in self.parts)
            and (not expected_ids or actual_ids == expected_ids)
            and all(part not in actual for part in self.absent)
            and all(pos >= 0 for pos in positions)
            and all(left < right for left, right in zip(positions, positions[1:]))
        )

    def __repr__(self):
        return f"notice fields {self.parts!r}, absent {self.absent!r}, ordered {self.ordered!r}"


def _stamped_batches(batches):
    batches = iter(batches)
    return lambda *args, **kw: [row | ({"group": kw["group"]} if "group" in kw else {}) for row in next(batches)]


@pytest.fixture
def slow(tmp_path, monkeypatch):
    cl = _land_module(
        "cl_slow", os.environ.get("CODETEAM_LAND", str(ROOT / "bin/codeteam-land")), tmp_path, monkeypatch
    )
    team = SimpleNamespace(
        dir=tmp_path,
        manifest="team.toml",
        zones={"cli": ["bin"], "forge": ["forge"]},
        m={"assistants": [{"name": "Designer", "role": "designer"}]},
        c=lambda key, default: "Orchestrator",
        notify=Mock(),
        log=Mock(),
        save_wo=Mock(),
        repo=tmp_path,
        integration="integration",
    )
    runs = ("tests cli (bin) 10.0 min", "unit tests (tests/unit) 6.0 min")

    def flag():
        return {
            "total_s": 960.0,
            "limit_s": 900,
            "steps": [
                {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 200.0},
                {"step": "unit tests (tests/unit)", "run_s": 360.0, "queued_s": 0.0},
            ],
        }

    def rows():
        return [
            {"step": "tests cli (bin)", "result": "pass", "seconds": 800.0, "queued": 200},
            {"step": "unit tests (tests/unit)", "result": "pass", "seconds": 360.0},
        ]

    def note(head, stage, *state, total="16.0", steps=runs, absent=()):
        heads = (head,) if isinstance(head, str) else head
        return _NoticeTokens(
            "SLOW TESTS",
            *heads,
            stage,
            f"tests ran {total} min",
            "waits excluded",
            "R-35 limit 15",
            *steps,
            *state,
            "not a hold",
            absent=absent,
            ordered=steps,
        )

    def request(wo="w1", stage=2, commit="abcdefghij", zone="cli", ident="slow#1", total="16.0", steps=runs, absent=()):
        return _NoticeTokens(
            f"SLOW TESTS FOLLOW-UP {ident}",
            ident,
            f"zone {zone}",
            wo,
            f"Stage {stage}",
            commit,
            f"tests ran {total} min",
            "R-35 limit 15",
            *steps,
            f"codeteam-land team.toml land <wo> --fixes {ident}",
            "Nothing is held",
            absent=absent,
            ordered=steps,
        )

    def run_stage2():
        stage_rows = rows()
        records = [
            {"wo": wo, "zone": "cli", "tree": f"tree{n}", "stage2": stage_rows, "slow_tests": {"old": True}}
            for n, wo in ((1, "w1"), (2, "w2"))
        ]
        with contextlib.ExitStack() as stack:
            values = {
                "checked_members": [(r, None) for r in records],
                "out": "abcdefghijk",
                "merge_checked_base": None,
                "changed_files": [],
                "own_base": "base",
                "now": "NOW",
                "queue_notices": None,
                "queue_entry": {"review": "pending"},
                "stage3_request": "review",
                "check_combined_members": (["cli"], ["cli"]),
            }
            for name, value in values.items():
                stack.enter_context(patch.object(cl, name, return_value=value))
            stack.enter_context(patch.object(cl, "Lock", return_value=contextlib.nullcontext()))
            queue = stack.enter_context(patch.object(cl, "queue_stage3", return_value={"Reviewer": ["w1"]}))
            with contextlib.redirect_stdout(io.StringIO()):
                cl.check_and_queue(team, SimpleNamespace(wo="w1"), ["w1", "w2"])
        return records, queue

    def run_recheck(outcome, landed):
        row = {"time": "then", "wo": "w1", "M": "abcdefghijk", "overlapping": [], "zones": ["cli"]}
        results = [
            {"name": "tests cli (bin)", "outcome": outcome, "seconds": 800.0, "queued": 200},
            {"name": "unit tests (tests/unit)", "outcome": "PASS", "seconds": 360.0},
        ]
        with contextlib.ExitStack() as stack:
            values = {
                "itest_checkout": "tree",
                "recheck_steps": ([], ["test"]),
                "team_env": {},
                "keep_recheck_logs": None,
                "landed_rec": landed,
                "now": "NOW",
            }
            for name, value in values.items():
                stack.enter_context(patch.object(cl, name, return_value=value))
            stack.enter_context(patch.object(cl, "step_results", side_effect=_stamped_batches([[], results])))
            apply = stack.enter_context(patch.object(cl, "apply_recheck_findings"))
            complete = stack.enter_context(patch.object(cl, "complete_recheck"))
            result = cl.recheck_one(team, [row])
        return row, result, apply, complete

    return SimpleNamespace(
        cl=cl,
        team=team,
        flag=flag,
        rows=rows,
        note=note,
        request=request,
        notice=_NoticeTokens,
        stage2=run_stage2,
        recheck=run_recheck,
    )


@pytest.fixture
def promotion(tmp_path, monkeypatch):
    cl = _land_module("cl_promote", "bin/codeteam-land", tmp_path, monkeypatch)
    cl.v54_unmoved = Mock(return_value=False)
    team = _land_team(cl, tmp_path, '[[assistants]]\nname = "Backporter"\nrole = "backporter"\n')
    C, stamp = "0123456789abcdef", "fedcba9876543210"
    C0, H1, C2 = "1" * 40, "2" * 40, "3" * 40

    def row(commit=C, result="pass", tests=None):
        return {
            "time": "now",
            "commit": commit,
            "result": result,
            "seconds": 1,
            "tests": tests if tests is not None else [{"name": "suite", "result": "pass", "seconds": 1}],
        }

    def save_rows(rows):
        (team.dir / "validation-results.jsonl").write_text("".join(json.dumps(value) + "\n" for value in rows))

    def save_finding(feature, finding):
        (team.dir / "findings").mkdir(exist_ok=True)
        (team.dir / "findings" / f"{feature}.json").write_text(json.dumps([finding]))

    def git_before_base(repo, *args, **kwargs):
        if args[:2] == ("merge-base", "--is-ancestor"):
            passed = args[-1] == "landing" or args[-2:] == ("base-old", "base-old")
            return SimpleNamespace(returncode=0 if passed else 1, stdout="", stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def fake_out(repo, *args, **kwargs):
        if args[:2] == ("rev-parse", "--abbrev-ref"):
            return "main"
        return "" if args[0] == "diff" else "base-old"

    @contextlib.contextmanager
    def ready(stamped=stamp):
        with (
            patch.object(cl, "git", side_effect=git_before_base) as git,
            patch.object(cl, "out", side_effect=fake_out),
            patch.object(cl, "stamp_docs", return_value=stamped) as stamping,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            yield git, stamping

    def validation(result, stage7):
        with (
            patch.object(cl, "halted", return_value=False),
            patch.object(cl, "stage6_target", return_value=C),
            patch.object(cl, "alpha_cfg", return_value={"local": True}),
            patch.object(cl, "validate_due", return_value=True),
            patch.object(cl, "validate_one", return_value=result),
            patch.object(cl, "stage7", stage7, create=True),
        ):
            return cl.cmd_validate_run(team, SimpleNamespace(once=True))

    def tick_out(repo, *args, **kwargs):
        return C + "\n" + C0 + "\n" if args[:1] == ("rev-list",) else fake_out(repo, *args, **kwargs)

    def tick_git(repo, *args, **kwargs):
        if args[:2] == ("merge-base", "--is-ancestor"):
            a, b = args[-2:]
            chain = [C0, H1, C, C2]
            passed = a == b or b == "landing" or (a in chain and b in chain and chain.index(a) <= chain.index(b))
            return SimpleNamespace(returncode=0 if passed else 1, stdout="", stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def tick(result, git):
        with (
            patch.object(cl, "halted", return_value=False),
            patch.object(cl, "drive_buildq_restart"),
            patch.object(cl, "runner_restart", return_value=False),
            patch.object(cl, "alpha_cfg", return_value={"host": "fake", "path": "/fake", "suite": "suite"}),
            patch.object(cl, "validate_due", return_value=True),
            patch.object(cl, "read_recheck", return_value=[]),
            patch.object(cl, "out", side_effect=tick_out),
            patch.object(cl, "check_at", return_value=result),
            patch.object(cl, "git", git),
            patch.object(cl, "stamp_docs", return_value=None),
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            cl.cmd_validate_run(team, SimpleNamespace(once=True))

    return SimpleNamespace(
        cl=cl,
        team=team,
        C=C,
        STAMP=stamp,
        C0=C0,
        H1=H1,
        C2=C2,
        row=row,
        save_rows=save_rows,
        save_finding=save_finding,
        ready=ready,
        git=git_before_base,
        out=fake_out,
        validation=validation,
        tick=tick,
        tick_git=tick_git,
    )


def _lock_held(team):
    with (team.dir / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(lock, fcntl.LOCK_UN)
        return False


def _review_case(cl, team):
    def review(wo):
        return json.loads((team.dir / "reviews" / f"{wo}.json").read_text())

    def queue(wo):
        record = {"wo": wo, "zone": "A", "tree": wo, "branch": "wo/A/" + wo}
        team.save_wo(record)

        def out(repo, *args):
            if args[0] == "rev-parse":
                return "base" if repo == team.repo else "tip-" + str(repo)
            if args[0] == "rev-list":
                return args[2]
            return "A/value" if args[0] == "diff-tree" else "own change"

        with (
            patch.object(cl, "checked_members", return_value=[(record, True)]),
            patch.object(cl, "merge_checked_base"),
            patch.object(cl, "changed_files", return_value=["A/value"]),
            patch.object(cl, "check_combined_members", return_value=(["A"], ["A"])),
            patch.object(cl, "queue_notices"),
            patch.object(cl, "out", side_effect=out),
        ):
            cl.check_and_queue(team, SimpleNamespace(wo=wo), [wo])
        return cl.entry_path(team, wo)

    def reviewed(wo):
        with patch.object(cl, "Team", return_value=team), patch.dict(os.environ, CODETEAM_SESSION="Kong"):
            cl.main([str(team.manifest), "reviewed", wo])

    def finding_args(zone="A"):
        return SimpleNamespace(
            feature="feat",
            same_as=None,
            wo=["w1"],
            zone=zone,
            where="A/a.py:1",
            severity=2,
            kind="spec",
            what="wrong",
            belongs="",
        )

    return SimpleNamespace(cl=cl, team=team, review=review, queue=queue, reviewed=reviewed, finding_args=finding_args)


@pytest.fixture
def reviewing(tmp_path, monkeypatch):
    cl = _land_module("cl_review", "bin/codeteam-land", tmp_path, monkeypatch)
    team = _land_team(
        cl,
        tmp_path,
        '[[lanes]]\nname = "A"\npath = "A"\n[[assistants]]\nname = "Perkins"\n[[assistants]]\nname = "Nagatha"\n',
    )
    return _review_case(cl, team)


@pytest.fixture
def tidy(tmp_path, monkeypatch):
    cl = _land_module("cl_tidy_io", "bin/codeteam-land", tmp_path, monkeypatch)
    cl.v54_unmoved = Mock(return_value=False)
    team = _land_team(cl, tmp_path, '[[lanes]]\nname = "A"\npath = "A"\n[[assistants]]\nname = "Nagatha"\n')

    def notice(has_line, after):
        ledger = tmp_path / "ledger"
        (ledger / "changelog").mkdir(parents=True)
        team.cfg["guard_ledger"] = str(ledger)
        if after:
            team.cfg["docs"] = {"enabled": True, "after": after}
        if has_line:
            (ledger / "changelog" / "w1.md").write_text("A line")
        case = _review_case(cl, team)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            case.queue("w1")
            case.reviewed("w1")
        return output.getvalue(), str(ledger)

    def step_runner(results, summaries):
        def run_steps(tree, steps, env, *, concurrent=True, on_result=None):
            for result in results:
                on_result(result)
            return False, summaries

        return run_steps

    def save_locks(invoke):
        original, seen = cl.save_feature, []

        def save(t, feature):
            seen.append(_lock_held(t))
            return original(t, feature)

        with patch.object(cl, "save_feature", side_effect=save), contextlib.redirect_stdout(io.StringIO()):
            invoke()
        return seen

    return SimpleNamespace(cl=cl, team=team, notice=notice, step_runner=step_runner, save_locks=save_locks)


@pytest.fixture
def services(tmp_path, monkeypatch):
    cl = _land_module("cl_service", "bin/codeteam-land", tmp_path, monkeypatch)
    team = _land_team(cl, tmp_path, "", observe_notices=False)

    class FakeLaunchctl:
        def __init__(self, loaded=None, bootstraps=None):
            self.loaded = dict(loaded or {})
            self.bootstraps = {label: list(results) for label, results in (bootstraps or {}).items()}
            self.events, self.prints = [], {}

        def run(self, argv, **kwargs):
            assert argv[0] == "launchctl"
            self.events.append(("run", list(argv)))
            action = argv[1]
            label = Path(argv[-1]).stem if action == "bootstrap" else argv[-1].rsplit("/", 1)[-1]
            if action == "print":
                self.prints[label] = self.prints.get(label, 0) + 1
                assert self.prints[label] <= 300, "print polling did not stop at the bound"
                remaining = self.loaded.get(label, 0)
                self.loaded[label] = max(remaining - 1, 0)
                return SimpleNamespace(returncode=0 if remaining else 113, stdout="", stderr="")
            if action == "bootstrap":
                results = self.bootstraps.get(label, [])
                rc, stderr = results.pop(0) if results else (0, "")
                return SimpleNamespace(returncode=rc, stdout="", stderr=stderr)
            assert action == "bootout"
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        def sleep(self, seconds):
            self.events.append(("sleep", seconds))

    @contextlib.contextmanager
    def environment(fake):
        with patch.object(Path, "home", return_value=tmp_path):
            agents = tmp_path / "Library/LaunchAgents"
            agents.mkdir(parents=True)
            with (
                patch.object(cl.subprocess, "run", side_effect=fake.run),
                patch.object(cl.time, "sleep", side_effect=fake.sleep),
                patch.object(cl.os, "getuid", return_value=501),
            ):
                yield agents

    return SimpleNamespace(cl=cl, team=team, fake=FakeLaunchctl, environment=environment)


@pytest.fixture(scope="module")
def lab_roles():
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        cl = load_script("codeteam_lab_role_text", "bin/codeteam")
    finally:
        sys.dont_write_bytecode = dont_write_bytecode

    def team(lab):
        return SimpleNamespace(
            manifest="example.toml",
            lab=lab,
            base="main",
            integration="integration",
            m={"land": {"enabled": True}},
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
        )

    def render(lab, template, v55=False):
        t = team(lab)
        if v55:
            t.m["land"]["v55"] = True
        role_keys = {
            "lane": "alpha",
            "coord": "Coord-alpha",
            "name": "Kong",
            "job": "",
            "cwd": "work",
            "walls": "files",
            "guide": "guide",
            "ledger": "ledger",
            "channel": "channel",
            "lane_channel": "alpha",
        }
        return cl.render((ROOT / "roles" / template).read_text(), {**cl.common_values(t), **role_keys})

    return SimpleNamespace(cl=cl, team=team, render=render)


@pytest.fixture
def restart(tmp_path, monkeypatch):
    cl = _land_module("cl_restart", "bin/codeteam-land", tmp_path, monkeypatch)
    cl.v54_unmoved = Mock(return_value=False)
    OLD, TIP = "aaaaaaaaaaaaaaaaaaaa", "0123456789abcdef0123"
    RUNNERS = {
        "queue-run": ("cmd_queue_run", "land"),
        "recheck-run": ("cmd_recheck_run", "recheck"),
        "validate-run": ("cmd_validate_run", "validate"),
    }

    def team_at(root, name="sample", land=True):
        teams = root / "teams"
        teams.mkdir(exist_ok=True)
        repo = root / "repo"
        (repo / "bin").mkdir(parents=True, exist_ok=True)
        (repo / "bin" / "codeteam-land").touch()
        manifest = teams / f"{name}.toml"
        manifest.write_text(
            f'repo = "{repo}"\nworktree_root = "{root / name}"\n'
            + ('[land]\norchestrator = "Skippy"\n' if land else "")
        )
        team = cl.Team(str(manifest))
        team.notify = Mock()
        return team

    def marker(team, command, requested_ts=101):
        path = team.dir / "restart" / f"{command}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"requested": "2026-11-10T00:00:00+00:00", "requested_ts": requested_ts, "tip": TIP})
        )
        return path

    def stage7_setup(team, already=False):

        def git(repo, *args, **kwargs):
            if args[:2] == ("merge-base", "--is-ancestor"):
                return SimpleNamespace(
                    returncode=0 if args[-1] == "landing" or args[-2] == args[-1] or already else 1,
                    stdout="",
                    stderr="",
                )
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        def out(repo, *args):
            if args[:2] == ("rev-parse", "--abbrev-ref"):
                return "main"
            if args[0] == "diff":
                return ""
            return TIP if already else OLD

        return (git, out)

    def make_team(root):
        return _land_team(cl, root, '[[lanes]]\nname = "A"\npath = "A"\n[[assistants]]\nname = "Nagatha"\n')

    def holder_row(stages, pid, team_key, wos, name="hold"):
        stages.mkdir(parents=True, exist_ok=True)
        (stages / f"{name}.json").write_text(
            json.dumps(
                {
                    "stage": "Stage 2",
                    "name": f"check of {', '.join(wos)}",
                    "pid": pid,
                    "started": "06:10",
                    "team": team_key,
                    "wos": wos,
                }
            )
        )

    def queue_marker(qdir):
        p = qdir.parent / "restart" / "buildq.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"requested": "now", "requested_ts": 1, "tip": "0123456789abcdef", "files": []}))
        return p

    def job(qdir, ticket, state, landing, key="unit A"):
        qdir.mkdir(parents=True, exist_ok=True)
        (qdir / f"{ticket}.json").write_text(
            json.dumps({"ticket": ticket, "key": key, "state": state, "env": {"CODETEAM_LANDING": landing}})
        )

    class StopLoop(Exception):
        pass

    def waited_job(team, command, requested_ts):
        def execute(*args):
            marker(team, command, requested_ts)
            if command == "validate-run":
                return {"commit": TIP, "result": "fail", "tests": []}
            return {"tests": []} if command == "recheck-run" else True

        return execute

    @contextlib.contextmanager
    def marker_probe(halted):
        with (
            patch.object(cl, "halted", return_value=halted) as halt,
            patch.object(cl, "advance_queue") as queue,
            patch.object(cl, "recheck_one") as recheck,
            patch.object(cl, "validate_one") as validate,
            patch.object(cl, "queue_maintenance", return_value=(0, 0)),
            patch.object(cl, "read_recheck", return_value=[]),
            patch.object(cl, "stage6_target", return_value=None),
            patch.object(cl, "alpha_cfg", return_value=None),
        ):
            yield SimpleNamespace(halt=halt, queue=queue, recheck=recheck, validate=validate)

    @contextlib.contextmanager
    def active_probe():
        with (
            patch.object(cl, "halted", return_value=False),
            patch.object(cl, "queue_maintenance", return_value=(0, 0)),
            patch.object(cl, "advance_queue") as queue,
            patch.object(cl, "read_recheck", return_value=[{"wo": "feature", "M": TIP}]),
            patch.object(cl, "pending_recheck", return_value=0),
            patch.object(cl, "recheck_one") as recheck,
            patch.object(cl, "stage6_target", return_value=TIP),
            patch.object(cl, "alpha_cfg", return_value={"local": True}),
            patch.object(cl, "validate_due", return_value=True),
            patch.object(cl, "validate_one", return_value={"commit": TIP, "result": "fail", "tests": []}) as validate,
        ):
            yield SimpleNamespace(queue=queue, recheck=recheck, validate=validate)

    @contextlib.contextmanager
    def waiting(job):
        with (
            patch.object(cl, "halted", side_effect=[False, StopLoop()]),
            patch.object(cl.time, "time", return_value=100),
            patch.object(cl.time, "sleep"),
            patch.object(cl, "queue_maintenance", return_value=(0, 0)),
            patch.object(cl, "prune_queue"),
            patch.object(cl, "land_entry", side_effect=job),
            patch.object(cl, "read_recheck", return_value=[{"wo": "feature", "M": TIP}]),
            patch.object(cl, "pending_recheck", return_value=0),
            patch.object(cl, "recheck_one", side_effect=job),
            patch.object(cl, "stage6_target", return_value=TIP),
            patch.object(cl, "alpha_cfg", return_value={"local": True}),
            patch.object(cl, "validate_due", return_value=True),
            patch.object(cl, "validate_one", side_effect=job),
        ):
            yield

    return SimpleNamespace(
        cl=cl,
        OLD=OLD,
        TIP=TIP,
        RUNNERS=RUNNERS,
        team_at=team_at,
        marker=marker,
        stage7_setup=stage7_setup,
        make_team=make_team,
        holder_row=holder_row,
        queue_marker=queue_marker,
        job=job,
        StopLoop=StopLoop,
        waited_job=waited_job,
        marker_probe=marker_probe,
        active_probe=active_probe,
        waiting=waiting,
    )


@pytest.fixture
def rechecking(tmp_path, monkeypatch):
    stub = load_script("root_recheck_tmutil", "tests/integration/stub_tmutil.py").stub_tmutil(tmp_path / "stub")
    STUB_PATH = f"{stub}:{os.environ.get('PATH', os.defpath)}"
    monkeypatch.setenv("PATH", STUB_PATH)
    cl = _land_module("cl_recheck", "bin/codeteam-land", tmp_path, monkeypatch)
    cl.v54_unmoved = Mock(return_value=False)

    def make_team(root):
        return _land_team(cl, root, "")

    def pool_case():
        first, second = (Mock(returncode=1), Mock(returncode=0))
        clock = threading.local()
        starts = iter([10, 12])
        main_thread = threading.current_thread()

        def now():
            return next(starts) if threading.current_thread() is main_thread else clock.end

        def communicate(end, text):
            clock.end = end
            return (text,)

        first.communicate.side_effect = lambda: communicate(15, "\n".join((f"line {i}" for i in range(35))))
        second.communicate.side_effect = lambda: communicate(17, "ok")
        with (
            patch.object(cl.subprocess, "Popen", side_effect=[first, second]),
            patch.object(cl.time, "time", side_effect=now),
            patch.object(cl, "records_pass", return_value=False),
        ):
            results = cl.step_results("tree", [("first", "a"), ("second", "b")], {})
        return results

    def failed_git(*args, **kwargs):
        if kwargs.get("check", True):
            raise SystemExit(1)
        return SimpleNamespace(returncode=1, stderr="  checkout refused  ")

    def lock_probe(blocked):
        return lambda team, records: blocked.append(_lock_held(team))

    return SimpleNamespace(
        cl=cl,
        STUB_PATH=STUB_PATH,
        make_team=make_team,
        stamped=_stamped_batches,
        pool_case=pool_case,
        failed_git=failed_git,
        lock_probe=lock_probe,
    )


@pytest.fixture(scope="module")
def branch_sweep():
    quiet_seed = load_script("root_sweep_quiet_seed", "tests/integration/quiet_seed.py").quiet_seed
    G = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]

    def load():
        os.environ.pop("SSH_AUTH_SOCK", None)
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader("codeteam_sweep", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module

    class FakeTeam:
        def __init__(self, repo, root):
            self.base, self.exchange, self.integration = "main", "integration", "integration"
            self.lab, self.prefix, self.product, self.target, self.backup = False, "lane/", "p", "integration", True
            self.m = {"land": {"enabled": True}}
            self.repo, self.root = repo, root

    def git(repo, *a):
        return subprocess.run([*G, "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()

    def refs(repo, prefix):
        return set(git(repo, "for-each-ref", "--format=%(refname:short)", prefix).split())

    class History:
        """A git fast-import stream. Each commit carries its whole tree, so a merge's tree is written out: the side merged
        in wins every file, which is git's own merge here (no case changes a file on both sides; clean_merge compares)."""

        def __init__(self):
            self.lines, self.trees = [], {}
            self.start = int(time.time()) - 3600

        def commit(self, files, message, *parents):
            mark = len(self.trees) + 1
            self.trees[mark] = files
            self.lines += [
                "commit refs/heads/main",
                f"mark :{mark}",
                f"committer t <t@t> {self.start + mark} +0000",
                f"data {len(message)}",
                message,
            ]
            self.lines += [f"from :{parents[0]}", *(f"merge :{p}" for p in parents[1:])] if parents else []
            self.lines.append("deleteall")
            for path, text in sorted(files.items()):
                self.lines += [f"M 100644 inline {path}", f"data {len(text)}", text]
            return mark

        def add(self, parent, branch, name, text):
            """One commit on `branch` writing `name`, after `parent`."""
            return self.commit({**self.trees[parent], name: text}, f"{branch}: {name}", parent)

        def merge(self, into, other, message):
            return self.commit({**self.trees[into], **self.trees[other]}, message, into, other)

        def write(self, repo, refs):
            """Import every commit, point each ref at its mark, and return each mark's commit id."""
            marks = Path(repo) / ".git" / "seed-marks"
            stream = [*self.lines, *(f"reset {ref}\nfrom :{mark}" for ref, mark in refs.items())]
            subprocess.run(
                [*G, "-C", str(repo), "fast-import", "--quiet", f"--export-marks={marks}"],
                input="\n".join(stream) + "\n",
                capture_output=True,
                text=True,
                check=True,
            )
            ids = {int(mark[1:]): sha for mark, sha in (line.split() for line in marks.read_text().splitlines())}
            marks.unlink()
            return ids

    def record(wo_dir, wo, kind, tip):
        name = f"{wo}.{kind}.json" if kind else f"{wo}.json"
        (wo_dir / name).write_text(json.dumps({"wo": wo, "branch": f"wo/A/{wo}", "tip": tip}))

    def build(d):
        """Seed every branch/record scenario with one fast-import and one push to the isolated bare origin."""
        origin, repo, root = d / "origin.git", d / "repo", d / "team"
        wo_dir = root / "land" / "wo"
        wo_dir.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
        quiet_seed(origin, bare=True)
        subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
        quiet_seed(repo)
        h = History()
        base = h.commit({}, "base")
        pushed = {"main": base, "integration": base, "landing": base}  # GitHub's copy of each branch
        landed, retired = {}, {}  # each work order's recorded tip

        def land(wo, landing, tip):
            landed[wo] = tip
            return h.merge(landing, tip, f"Merge {wo} into landing")

        # landed at its recorded tip
        pushed["wo/A/landed"] = h.add(base, "wo/A/landed", "landed.txt", "1")
        landing = land("landed", base, pushed["wo/A/landed"])
        # GitHub holds an older state of the landed tip
        pushed["wo/A/older"] = h.add(base, "wo/A/older", "older.txt", "1")
        landing = land("older", landing, h.add(pushed["wo/A/older"], "wo/A/older", "older.txt", "2"))
        # GitHub holds the copy from before a rebase; the rebased copy landed, so every patch is on landing
        pushed["wo/A/rebased"] = h.add(base, "wo/A/rebased", "rebased.txt", "1")
        main = h.add(base, "main", "main.txt", "moved on")
        landing = land("rebased", landing, h.add(main, "wo/A/rebased", "rebased.txt", "1"))
        # landed, then integration merged in: the commits beyond the recorded tip are on landing already
        t = h.add(base, "wo/A/remerged", "remerged.txt", "1")
        landing = land("remerged", landing, t)
        main = h.add(main, "main", "main.txt", "moved on again")
        landing = h.merge(landing, main, "Merge branch 'main' into landing")
        pushed["wo/A/remerged"] = h.merge(t, main, "Merge branch 'main' into wo/A/remerged")
        # landed as a squash (as codeteam-land lands), then integration merged in: its own commits never match landing one
        # by one (`git cherry`), and every commit outside the recorded tip and landing is a clean merge (#3996, D359)
        t = h.add(base, "wo/A/squashed", "squashed.txt", "1")
        t = landed["squashed"] = h.add(t, "wo/A/squashed", "squashed.txt", "2")
        landing = h.commit({**h.trees[landing], "squashed.txt": "2"}, "squashed (A)", landing)
        main = h.add(main, "main", "main.txt", "moved on a third time")
        landing = h.merge(landing, main, "Merge branch 'main' into landing")
        pushed["wo/A/squashed"] = h.merge(t, main, "Merge branch 'main' into wo/A/squashed")
        # landed, then one more commit pushed that never landed
        t = h.add(base, "wo/A/beyond", "beyond.txt", "1")
        landing = land("beyond", landing, t)
        pushed["wo/A/beyond"] = h.add(t, "wo/A/beyond", "beyond.txt", "2")
        # retired: wo-retire kept the tip as refs/archive/wo/<wo> (not for noarchive)
        for wo in ("retired", "noarchive", "reject"):
            retired[wo] = pushed[f"wo/A/{wo}"] = h.add(base, f"wo/A/{wo}", f"{wo}.txt", "1")
        # open: still being worked on
        pushed["wo/A/open"] = h.add(base, "wo/A/open", "open.txt", "1")
        # landed, but its tree is still checked out
        pushed["wo/A/busy"] = h.add(base, "wo/A/busy", "busy.txt", "1")
        landing = land("busy", landing, pushed["wo/A/busy"])
        # no record, landed before landing's history was rewritten: only the archived copy of landing holds it
        pushed["wo/A/prerewrite"] = h.add(base, "wo/A/prerewrite", "prerewrite.txt", "1")
        old_landing = h.merge(landing, pushed["wo/A/prerewrite"], "Merge prerewrite into landing")
        # GitHub only, no record, a commit of its own
        pushed["wo/A/norecord"] = h.add(base, "wo/A/norecord", "norecord.txt", "1")
        # The landing tool deleted the local branch of what landed or was retired: only open and busy stay here.
        ids = h.write(
            repo,
            {
                "refs/heads/main": main,
                "refs/heads/integration": base,
                "refs/heads/landing": landing,
                "refs/heads/wo/A/open": pushed["wo/A/open"],
                "refs/heads/wo/A/busy": pushed["wo/A/busy"],
                "refs/archive/wo/retired": retired["retired"],
                "refs/archive/wo/reject": retired["reject"],
                "refs/archive/landing-before-rewrite": old_landing,
            },
        )
        git(repo, "read-tree", "-m", "-u", "HEAD")
        git(repo, "remote", "add", "origin", str(origin))
        git(repo, "push", "-q", "origin", *(f"{ids[mark]}:refs/heads/{branch}" for branch, mark in pushed.items()))
        hook = origin / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nif grep -q refs/archive/wo/reject; then echo refused >&2; exit 1; fi\nexit 0\n")
        hook.chmod(0o755)
        for wo, tip in landed.items():
            record(wo_dir, wo, "landed", ids[tip])
        for wo, tip in retired.items():
            record(wo_dir, wo, "retired", ids[tip])
        record(wo_dir, "open", "", ids[pushed["wo/A/open"]])
        # Register the checked-out busy work order only after copying: Git records absolute paths.
        return origin, repo, root

    def environment(home: Path) -> dict[str, str]:
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("CODETEAM_", "HERDR_", "GIT_")) and key != "SSH_AUTH_SOCK"
        }
        env.update(
            HOME=str(home),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@t",
            GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@t",
        )
        return env

    @contextlib.contextmanager
    def fixture():
        with tempfile.TemporaryDirectory(prefix="case-", dir=seed_dir) as folder:
            root = Path(folder) / "fixture"
            shutil.copytree(SEED_ROOT, root)
            origin, repo, team_root = root / "origin.git", root / "repo", root / "team"
            with patch.dict(os.environ, environment(root / "home"), clear=True):
                git(repo, "remote", "set-url", "origin", str(origin))
                git(repo, "worktree", "add", "-q", str(root / "busy-tree"), "wo/A/busy")
                yield origin, repo, team_root

    def sweep_output(ct, repo, root):
        """The sweep's count and what it printed."""
        import contextlib
        import io

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            n = ct.sweep_landed_branches(FakeTeam(repo, root), {"lanes": {"A": {}}}, dry_run=False)
        return n, out.getvalue()

    previous_bytecode = sys.dont_write_bytecode
    try:
        with tempfile.TemporaryDirectory(prefix="sweep-branches-seed-", dir=ROOT) as seed_dir:
            SEED_ROOT = Path(seed_dir) / "seed"
            (SEED_ROOT / "home").mkdir(parents=True)
            with patch.dict(os.environ, environment(SEED_ROOT / "home"), clear=True):
                build(SEED_ROOT)
                ct = load()
            yield SimpleNamespace(
                ct=ct, FakeTeam=FakeTeam, git=git, refs=refs, fixture=fixture, sweep_output=sweep_output
            )
    finally:
        sys.dont_write_bytecode = previous_bytecode


@pytest.fixture(scope="module")
def doc_fix(tmp_path_factory, request):
    land_runner = load_script("root_doc_fix_runner", "tests/integration/land_runner.py").land_runner
    W = tmp_path_factory.mktemp("land-doc-fix")
    REPO, ROOT, BUILD_QUEUE = W / "repo", W / "team", W / "build-queue"
    MANIFEST = W / "team.toml"
    LIB = "// Library.\npub fn read() -> u32 {\n    1 // value\n}\n"
    TOOL = '"""Original documentation."""\ndef run():\n    return 1\n'

    def git(tree, *args):
        result = subprocess.run(
            ["git", "-C", str(tree), *args],
            capture_output=True,
            text=True,
            env=dict(
                os.environ,
                GIT_AUTHOR_NAME="test",
                GIT_AUTHOR_EMAIL="test@example.invalid",
                GIT_COMMITTER_NAME="test",
                GIT_COMMITTER_EMAIL="test@example.invalid",
            ),
        )
        if result.returncode:
            raise RuntimeError(f"git {args}: {result.stdout}{result.stderr}")
        return result.stdout

    def land_env(session):
        env = {k: v for k, v in os.environ.items() if k not in ("CODETEAM_SESSION", "CODETEAM_SWT")}
        env.update(
            HOME=str(W / "home"),
            CODETEAM_QUEUE_DIR=str(BUILD_QUEUE),
            GIT_AUTHOR_NAME="test",
            GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="test",
            GIT_COMMITTER_EMAIL="test@example.invalid",
        )
        if session is not None:
            env["CODETEAM_SESSION"] = session
        return env

    def must_land(*args, session=None):
        result = land(*args, session=session)
        if result.returncode:
            raise RuntimeError(f"{args}: {result.stdout}{result.stderr}")
        return result

    def record(name):
        return json.loads((ROOT / "land" / "wo" / f"{name}.json").read_text())

    def review(name):
        return json.loads((ROOT / "land" / "reviews" / f"{name}.json").read_text())

    def queued(name):
        return next(p for p in (ROOT / "land" / "queue").glob("*.json") if name in json.loads(p.read_text())["wos"])

    def files_under(directory):
        return {
            str(p.relative_to(directory)): p.read_bytes()
            for p in directory.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(directory).parts
        }

    def snapshot(tree):
        return (
            files_under(tree),
            git(tree, "ls-files", "-s"),
            git(tree, "diff", "--cached", "--name-only"),
            git(tree, "rev-parse", "HEAD"),
        )

    def gate_lines():
        path = W / "gate.log"
        return path.read_text().splitlines() if path.exists() else []

    def cut_and_queue(name):
        tree = Path(must_land("wo-cut", "A", name).stdout.strip())
        (tree / "A/src/lib.rs").write_text(LIB.replace("    1 //", "    2 //"))
        git(tree, "add", "-A")
        git(tree, "commit", "-qm", f"code change {name}")
        before = len(gate_lines())
        must_land("land", name)
        rec, row = record(name), review(name)
        if (
            len(gate_lines()) <= before
            or not rec.get("stage2")
            or row.get("state") != "pending"
            or row.get("reviewers") != {"Kong": "pending"}
        ):
            raise RuntimeError(f"{name}: Stage 2 or pending Kong review missing: {rec}, {row}")
        return Path(rec["tree"])

    def setup():
        REPO.mkdir()
        BUILD_QUEUE.mkdir()
        for path, text in {
            "A/src/lib.rs": LIB,
            "A/tool.py": TOOL,
            "A/README.md": "# Documentation\n",
            "A/Cargo.toml": '[package]\nname = "a"\nversion = "0.1.0"\n',
            "B/README.md": "# Lane B\n",
        }.items():
            (REPO / path).parent.mkdir(parents=True, exist_ok=True)
            (REPO / path).write_text(text)
        git(REPO, "init", "-q", "-b", "main")
        git(REPO, "add", "-A")
        git(REPO, "commit", "-qm", "init")
        git(REPO, "branch", "integration")
        git(REPO, "branch", "landing")
        MANIFEST.write_text(f'''repo = "{REPO}"
    integration = "integration"
    worktree_root = "{ROOT}"
    [[lanes]]
    name = "A"
    path = "A"
    [[lanes]]
    name = "B"
    path = "B"
    [land]
    guard_ledger = "{W / "ledger"}"
    check = ""
    test = "echo {{zone}} >> {W / "gate.log"}"
    gates = ""
    seed_index = false
    interface = false
    codegraph = false
    notify = "echo {{kind}} {{to}} {{text}} >> {W / "notify.log"}"
    bob_notify = "true"
    ''')
        must_land("install-hook")

    land = land_runner("cl_doc_fix", MANIFEST, land_env)
    setup()
    try:
        yield SimpleNamespace(
            W=W,
            REPO=REPO,
            ROOT=ROOT,
            BUILD_QUEUE=BUILD_QUEUE,
            MANIFEST=MANIFEST,
            LIB=LIB,
            TOOL=TOOL,
            land=land,
            git=git,
            must_land=must_land,
            record=record,
            review=review,
            queued=queued,
            files_under=files_under,
            snapshot=snapshot,
            gate_lines=gate_lines,
            cut_and_queue=cut_and_queue,
        )
    finally:
        if request.session.testsfailed:
            print(f"doc-fix fixture retained for inspection: {W}")
        else:
            shutil.rmtree(W)


@pytest.fixture
def pruning(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    from codeteam_prune_reused import prune_reused_trees

    class Pruning:
        NOW = 1704067200
        OLD = NOW - 200000
        NEWER = NOW - 100000
        RECENT = NOW - 3600
        A = "0123456789abcdef"
        B = "fedcba9876543210"

        def __init__(self):
            self.base = tmp_path
            self.root = self.base / "team space"
            self.tree = self.root / "land" / "itest"
            self.tree.mkdir(parents=True)
            self.manifest = self.base / "demo.toml"
            self.manifest.write_text(f'worktree_root = "{self.root}"\n[land]\nenabled = true\n')
            self.queue = self.base / "queue"
            self.queue.mkdir()
            self.queued = Mock(return_value=set())
            self.runs = Mock(return_value=None)
            self.clones = Mock(return_value={"itest": self.tree})
            self.held = Mock(return_value=set())
            self.popen = Mock()

        def prune(self, manifests=None, dry_run=False):
            with contextlib.redirect_stdout(io.StringIO()):
                return prune_reused_trees(
                    [self.manifest] if manifests is None else manifests,
                    self.queue,
                    self.queued,
                    self.runs,
                    self.clones,
                    self.held,
                    now=self.NOW,
                    dry_run=dry_run,
                    popen=self.popen,
                )

        def copies(self, output):
            deps = self.tree / output / "debug" / "deps"
            deps.mkdir(parents=True)
            old = [deps / f"libfoo-{self.A}.rlib", deps / f"foo-{self.A}.d"]
            new = [deps / f"libfoo-{self.B}.rlib", deps / f"foo-{self.B}.d"]
            for paths, mtime in ((old, self.OLD), (new, self.NEWER)):
                for path, data in zip(paths, (b"abc", b"de")):
                    path.write_bytes(data)
                    os.utime(path, (self.OLD, mtime))
            return old, new

    return Pruning()


@pytest.fixture
def host_reserving(tmp_path, monkeypatch):
    cl = _land_module("cl_host_reserve_zit", "bin/codeteam-land", tmp_path, monkeypatch)
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    from codeteam_host_reservation import HostReservation

    now = 1794744000.0  # 2026-11-15 12:00:00 UTC
    clock = SimpleNamespace(time=lambda: now, strftime=time.strftime, localtime=time.gmtime)

    def team(stem="moot"):
        return SimpleNamespace(manifest=Path(f"/x/teams/{stem}.toml"), c=lambda key, default=None: default, v55=False)

    def due(tier, said):
        with (
            patch.object(cl, "HERE", tmp_path / "bin"),
            patch.object(cl, "time", clock),
            patch.object(cl, "_RESERVATION_SAID", said),
            patch.object(cl, "halted", return_value=False),
            patch.object(cl, "runner_unmoved", return_value=False),
            patch.object(cl, "stage6_target", return_value="c0ffee1234567890"),
            patch.object(cl, "alpha_cfg", return_value=tier),
            patch.object(cl, "validation_rows", return_value=[]),
            patch.object(cl, "move_tip", return_value=None),
            patch.object(cl, "stage_rows", return_value=[]),
            patch.object(cl, "validate_due", return_value=True),
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            return cl.due_validation(team()), out.getvalue()

    def run_cmd(fn, stem, **args):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with (
            patch.object(cl, "HERE", tmp_path / "bin"),
            patch.object(cl, "time", clock),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            try:
                fn(team(stem), SimpleNamespace(**args))
            except SystemExit as ex:
                code = ex.code
        return code, out.getvalue(), err.getvalue()

    return SimpleNamespace(cl=cl, store=HostReservation(tmp_path / "run"), now=now, due=due, run_cmd=run_cmd)


@pytest.fixture
def batch_record_teams(tmp_path, monkeypatch, land):
    """Two real teams share a queue; queue_batch stays admitted behind the real itest lock.

    Only the producer/admission/queue-reader interface runs. The child restores SIGINT
    handling so it unwinds before lock release even under Stage 6's ignored SIGINT;
    a cleanup timeout kills and reaps it before the lock is released.
    """
    import signal

    with tempfile.TemporaryDirectory(prefix="batch-record-team-", dir=tmp_path) as directory:
        root = Path(directory)
        qdir = root / "run" / "queue"
        monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(qdir))
        teams, queued = [], []
        for name in ("A", "B"):
            home = root / name
            home.mkdir()
            team = _land_team(land, home, "", observe_notices=False)
            entry = {"wo": "same-order", "wos": ["same-order"], "tip": "unused",
                     "base": "unused", "review": "land", "queued": "2026-11-25"}
            path = team.dir / "queue" / "01-same-order.json"
            path.write_text(json.dumps(entry))
            team.save_wo({"wo": "same-order", "tree": str(team.repo), "base": "unused"})
            teams.append(team)
            queued.append({path: entry})
        driver = root / "drive.py"
        driver.write_text(
            "import importlib.machinery, importlib.util, signal, sys\n"
            "signal.signal(signal.SIGINT, signal.default_int_handler)\n"
            "try:\n"
            "    loader = importlib.machinery.SourceFileLoader('batch_record_driver', sys.argv[1])\n"
            "    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))\n"
            "    loader.exec_module(cl)\n"
            "    team = cl.Team(sys.argv[2])\n"
            "    cl.queue_batch(team, cl.entries(team), cl)\n"
            "except KeyboardInterrupt:\n"
            "    pass\n"
        )
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "HERDR_", "GIT_", "JJ_"))}
        env.update(CODETEAM_QUEUE_DIR=str(qdir), GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_CONFIG_NOSYSTEM="1")
        stages = qdir.parent / "restart" / "stages"

        def waits():
            return tuple(land.queue_rows(team, rows)[0][1]["text"] for team, rows in zip(teams, queued))

        with land.itest_lock(teams[0].dir):
            # Stage 6's background shell ignores SIGINT; cover that inheritance in every run.
            previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
            try:
                child = subprocess.Popen([sys.executable, "-I", str(driver), str(ROOT / "bin/codeteam-land"),
                                          str(teams[0].manifest)], cwd=root, env=env,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            finally:
                signal.signal(signal.SIGINT, previous)
            try:
                deadline = time.monotonic() + 30  # Deadlock guard, not an elapsed-time assertion.
                while True:
                    live = []
                    for path in stages.glob("*.json"):
                        try:
                            row = json.loads(path.read_text())
                        except (OSError, ValueError):
                            continue
                        if row.get("pid") == child.pid:
                            live.append(row)
                    if live:
                        break
                    if child.poll() is not None:
                        out, err = child.communicate()
                        pytest.fail(f"batch exited before admission: {out}{err}")
                    if time.monotonic() >= deadline:
                        pytest.fail("batch did not reach admission while the itest lock was held")
                    time.sleep(0.01)
                yield SimpleNamespace(waits=waits, land=land, qdir=qdir)
            finally:
                if child.poll() is None:
                    child.send_signal(signal.SIGINT)
                try:
                    out, err = child.communicate(timeout=30)
                except subprocess.TimeoutExpired:
                    child.kill()
                    out, err = child.communicate()
                    pytest.fail(f"batch child did not stop after SIGINT; killed: {out}{err}")
                assert child.returncode == 0, out + err
                assert not list(stages.glob("*.json"))


@pytest.fixture
def sent_back_findings(tmp_path, monkeypatch):
    cl = _land_module("cl_v55_findings", "bin/codeteam-land", tmp_path, monkeypatch)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected command")))
    team = SimpleNamespace(v55=True, dir=tmp_path)

    def args(feature=None, open=False, zone=None, json=False):
        return SimpleNamespace(feature=feature, open=open, zone=zone, json=json)

    def write(folder, name, data):
        path = team.dir / folder / f"{name}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(data))

    def finding():
        write(
            "findings",
            "feature",
            [
                {
                    "id": "feature#1",
                    "state": "open",
                    "severity": 2,
                    "kind": "bug",
                    "zone": "app",
                    "wos": ["wo1"],
                    "by": "reviewer",
                    "also": ["peer"],
                    "where": "old.py:1",
                    "what": "old problem",
                }
            ],
        )

    def held(change="alpha", zone="app", what="new problem"):
        write(
            "sent-back",
            change,
            {
                "change_id": change,
                "commit_id": "1234567890abcdef",
                "zone": zone,
                "findings": [{"where": "new.py:2", "severity": 1, "what": what}],
                "time": "2026-11-14T10:00:00-06:00",
                "previous_approval": None,
            },
        )

    def approve(change, time):
        write(
            "approvals",
            change,
            {"change_id": change, "commit_id": "newcommit", "approved": time, "how": "review", "previous": None},
        )

    return SimpleNamespace(cl=cl, team=team, args=args, write=write, finding=finding, held=held, approve=approve)


@pytest.fixture
def sparse_paths(tmp_path, monkeypatch):
    cl = _land_module("cl_v55_cut_paths", "bin/codeteam-land", tmp_path, monkeypatch)
    repo = tmp_path / "repo"
    (repo / "feature").mkdir(parents=True)
    for name in ("feature/z.py", "feature/a.py", "root-z.lock", "root-a.lock"):
        (repo / name).touch()
    config = tmp_path / "config"
    config.write_text('[user]\nname = "Test User"\nemail = "test@example.invalid"\n')
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "JJ_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for args in (
        ("init", "-b", "zone/app"),
        ("add", "."),
        ("-c", "user.name=Test User", "-c", "user.email=test@example.invalid",
         "commit", "--no-gpg-sign", "-m", "sparse paths"),
    ):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)
    cl.codeteam_jj._jj(["git", "init", "--colocate"], repo, config, None)
    team = SimpleNamespace(
        repo=repo,
        root=tmp_path,
        dir=tmp_path / "land",
        m={"lanes": [{"name": "app", "deps": ["lib", "tools"]}]},
        zones={"app": ["default/app"], "lib": ["deps/lib"], "tools": ["deps/tools"]},
        c=lambda key, default: {"root_files": ["shared.lock", "root-*.lock"]}.get(key, default),
        save_wo=Mock(),
    )
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "config"))
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(
        cl, "ensure_zone_folder", Mock(side_effect=lambda team, zone, cfg: (tmp_path / "zwt" / zone, f"zone/{zone}"))
    )
    monkeypatch.setattr(cl, "root_links", Mock())
    monkeypatch.setattr(cl, "now", Mock(return_value="now"))
    monkeypatch.setattr(cl, "out", Mock(return_value="base"))
    monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(return_value=[]), exclude=Mock()))
    add = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", add)
    return SimpleNamespace(cl=cl, team=team, add=add)


def _plan_check_case(tmp_path, planned):
    tree = tmp_path / "repo"
    tree.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "Test User"\nemail = "test@example.invalid"\n')
    env = dict(
        os.environ,
        HOME=str(home),
        CODETEAM_HOME=str(home / "codeteam"),
        JJ_CONFIG=str(config),
        JJ_USER="Test User",
        JJ_EMAIL="test@example.invalid",
        SSH_AUTH_SOCK=str(tmp_path / "dummy.sock"),
        GIT_SSH_COMMAND="codeteam-own timeout -o BatchMode=yes",
    )

    def jj(*args):
        subprocess.run(["jj", *args], cwd=tree, env=env, check=True, capture_output=True, text=True)

    jj("git", "init")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    (tree / "planned.txt").write_text("base\n")
    (tree / "unplanned.txt").write_text("base\n")
    jj("commit", "-m", "base")
    jj("bookmark", "create", "base", "-r", "@-")
    (tree / "planned.txt").write_text("changed\n")
    (tree / "unplanned.txt").write_text("changed\n")
    (tree / ".test-record-preflight-plan.jsonl").write_text(
        json.dumps({"time": "2026-01-02T03:04:05+00:00", "files": planned}) + "\n"
    )
    team = tmp_path / "team"
    wo_dir = team / "land/wo"
    wo_dir.mkdir(parents=True)
    (wo_dir / "job.json").write_text(json.dumps({"tree": str(tree), "bookmark": "base", "zone": "cli"}))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "test"\nrepo = {json.dumps(str(tree))}\nbase = "base"\nworktree_root = {json.dumps(str(team))}\n[land]\nv55 = true\n'
    )
    coordinator = tmp_path / "coordinator"
    coordinator.mkdir()
    result = subprocess.run(
        [sys.executable, str(ROOT / "bin/codeteam"), "plan-check", str(manifest), "job"],
        cwd=coordinator,
        env=env,
        capture_output=True,
        text=True,
    )
    return (result, team)


@pytest.fixture
def plan_check_case(tmp_path):
    return lambda planned: _plan_check_case(tmp_path, planned)


_OWN_STUB = '#!/bin/sh\ncase "$1" in\n    stdio)\n        cat\n        printf \'err\\n\' >&2\n        exit 7\n        ;;\n    term)\n        sleep 30 &\n        child=$!\n        trap \'kill "$child"; wait "$child"; exit 3\' TERM\n        printf \'ready\\n\'\n        wait "$child"\n        ;;\n    timeout)\n        exec sleep 20\n        ;;\n    *) exit 99 ;;\nesac\n'
_OWN_HARNESS = "import importlib.machinery, importlib.util, sys\nloader = importlib.machinery.SourceFileLoader('own', %r)\nspec = importlib.util.spec_from_loader('own', loader)\nown = importlib.util.module_from_spec(spec)\nloader.exec_module(own)\nown.SSH = sys.argv[1]\nsys.exit(own.main(sys.argv[2:]))\n"


@pytest.fixture(scope="module")
def own_seed():
    with tempfile.TemporaryDirectory(prefix="own-e2e-seed-", dir=ROOT) as folder:
        seed = Path(folder) / "seed"
        (seed / "home").mkdir(parents=True)
        (seed / "ssh").write_text(_OWN_STUB)
        (seed / "ssh").chmod(0o755)
        yield seed


@pytest.fixture
def own_processes(own_seed):
    with tempfile.TemporaryDirectory(prefix="case-", dir=own_seed.parent) as folder:
        root = Path(folder) / "fixture"
        shutil.copytree(own_seed, root)
        stub = root / "ssh"
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("CODETEAM_", "HERDR_", "GIT_")) and key != "SSH_AUTH_SOCK"
        }
        env.update(
            HOME=str(root / "home"),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            PATH=str(root) + os.pathsep + os.environ.get("PATH", ""),
        )
        own = str(ROOT / "bin" / "codeteam-own")
        script = _OWN_HARNESS % own

        def harness(ssh, *argv, **kw):
            return subprocess.run([sys.executable, "-c", script, str(ssh), *argv], capture_output=True, **kw)

        yield SimpleNamespace(root=root, stub=stub, env=env, own=own, script=script, harness=harness)


@pytest.fixture
def put_back_merge(tmp_path, monkeypatch):
    cl = _land_module("cl_put_back", "bin/codeteam-land", tmp_path, monkeypatch)
    for key, value in {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
    }.items():
        monkeypatch.setenv(key, value)

    def sh(cmd, cwd):
        return subprocess.run(cmd, shell=True, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    def left_on_merge(name):
        repo = tmp_path / name / "repo"
        repo.mkdir(parents=True)
        sh("git init -q -b main && echo a > a.txt && git add -A && git commit -qm init", repo)
        sh(
            "git checkout -q -b wo/orc/docs && mkdir docs && echo doc > docs/lane.md && git add -A && git commit -qm docs"
            " && git checkout -q main && git branch wo/z/w1",
            repo,
        )
        tree = tmp_path / name / "w1"
        sh(f"git worktree add -q {tree} wo/z/w1", repo)
        sh("echo code > code.txt && git add -A && git commit -qm w1", tree)
        rec = {"wo": "w1", "tree": str(tree), "branch": "wo/z/w1", "tip": sh("git rev-parse HEAD", tree)}
        partner = {"wo": "docs", "tip": sh("git rev-parse wo/orc/docs", repo)}
        cl.merge_set_tips(tree, [(rec, False), (partner, True)])
        return rec, tree

    def put_back(rec):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            cl.put_back_set_merge(rec)
        return said.getvalue()

    def on_branch(tree):
        result = subprocess.run(
            "git symbolic-ref -q --short HEAD", shell=True, cwd=tree, capture_output=True, text=True
        )
        return result.stdout.strip() if result.returncode == 0 else None

    return SimpleNamespace(left_on_merge=left_on_merge, sh=sh, put_back=put_back, on_branch=on_branch)


_JJ_CONFIG_WRITE = """from pathlib import Path
import sys
home, event, sandbox, unrelated = map(Path, (str(Path.home()), *sys.argv[1:]))
root = home / '.config' / 'jj'
if str(event) == 'sandbox_user_config':
    (root / 'config.toml').write_text('[user]\\nname = "unexpected sandbox write"\\n')
else:
    repo = sandbox if str(event) == 'sandbox_repo_registration' else unrelated
    payload = str(repo / 'repo' / '.jj' / 'repo').encode()
    size, encoded = len(payload), bytearray()
    while size > 127:
        encoded.append((size & 127) | 128)
        size >>= 7
    encoded.append(size)
    entry = root / 'repos' / 'written-during-command'
    entry.mkdir(parents=True)
    (entry / 'metadata.binpb').write_bytes(b'\\x0a' + encoded + payload)
"""


@pytest.fixture
def jj_user_config_case(tmp_path, monkeypatch):
    home = tmp_path / "isolated-home"
    (home / ".config" / "jj").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    # Import after HOME is contained. These are the existing exported fixture
    # functions, not fakes of TeamSandbox or its command runner.
    from test_land_v55_real import TeamSandbox, config_state, repository_seed, sandbox

    seed = inspect.unwrap(repository_seed)()

    @contextmanager
    def legacy_sandbox():
        # This is the existing zone consumer's one-argument export contract:
        # its TeamSandbox lives in pytest tmp_path, not the module's SEED.
        root = tmp_path / "legacy-sandbox"
        root.mkdir()
        before = config_state(home / ".config" / "jj")
        try:
            yield TeamSandbox(root, seed)
        finally:
            assert config_state(home / ".config" / "jj") == before, "legacy user config changed (R-27)"

    def exercise(event):
        if event == "legacy_sandbox_repo_registration":
            fixture = legacy_sandbox()
            event = "sandbox_repo_registration"
        else:
            fixture = contextmanager(inspect.unwrap(sandbox))(seed)
        with fixture as box:
            assert box.env["HOME"] == str(home)
            box.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    _JJ_CONFIG_WRITE,
                    event,
                    str(box.root),
                    str(tmp_path / "unrelated-team"),
                ]
            )

    return exercise
