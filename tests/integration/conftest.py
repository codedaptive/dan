"""Shared setup for root interface tests; no live team is used.

Over 150 lines intentionally: this folder has one setup file for its distinct
real hook/process/repository fixtures; the test files contain cases only.
"""

import contextlib
import io
import json
import os
import plistlib
import shutil
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]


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
        from dan.hooks.session import Session
        from dan.hooks.harness_guard.main import main
        from dan.testing.hooks import tree_inputs
        raw = json.dumps({"tool_name": "Bash", "tool_input": {"command": expand(command)},
                          "cwd": expand(cwd) if cwd else str(folder)})
        ctx = Session(**tree_inputs(folder, env, raw))
        try:
            main(ctx)
        except SystemExit as result:
            assert result.code == 0, ctx.stderr.getvalue()
        return "deny" if '"deny"' in ctx.stdout.getvalue() else "allow"

    return decide


@pytest.fixture
def stop_hook(tmp_path):
    from dan.hooks.session import Session
    from dan.hooks.zone_guard.main import main
    from dan.model.process import Result
    from dan.testing.hooks import hook_inputs, populate

    def record(kind, text):
        content = text if kind == "user" else [{"type": "text", "text": text}]
        return json.dumps({"type": kind, "message": {"content": content}}) + "\n"

    def run(late_reply, state, given):
        transcript = "/home/t.jsonl"
        manifest = "/ct/teams/tessera.toml"
        state_path = "/ct/run/ctx/tessera-Kong.json"
        env = dict(CODETEAM_SESSION="Kong", CODETEAM_HOME="/ct", CODETEAM_MANIFEST=manifest,
                   CODETEAM_BIN="/codeteam")
        event = dict(transcript_path=transcript, session_id="s-1", stop_hook_active=False)
        if given is not None:
            event["last_assistant_message"] = given
        ctx = Session(**hook_inputs(env, json.dumps(event)))
        files, clock, proc = ctx.ports.files, ctx.ports.clock, ctx.ports.proc
        clock.sleep(10)
        populate(files, [], {
            manifest: 'product = "tessera"\n',
            state_path: json.dumps(dict(state, session="s-1")),
            transcript: record("user", "[codeteam] #1 REQUEST") + record("assistant", "Writing the handoff now."),
        }, {})
        reply = record("assistant", "Filed.\n\nReady. Run /compact now.")
        if late_reply is None:
            files.append(transcript, reply)
        else:
            clock.call_later(late_reply, lambda: files.append(transcript, reply))

        def compact(call):
            assert call.new_session
            assert call.argv == ("/codeteam", "compact-now", manifest, "Kong", transcript)
            return 0, Result(0)

        proc.programs["/codeteam"] = compact
        main(ctx, "stop")
        assert len(proc.processes) <= 1
        return bool(proc.processes), json.loads(files.read_text(state_path))

    return run


@pytest.fixture
def interface_api():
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
            {"name": "a", "path": ".", "owns": ["bin/tool", "lib/dan/libmod.py", "lib/dan/tool.py", "share/zone.py", "share/team.py"]},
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
        "lib/dan/libmod.py": "def helper(): pass\ndef other(): pass\n",
        "share/zone.py": "",
        "share/team.py": "",
        "consumer/user.py": (
            "from dan.libmod import helper\nimport dan.libmod as libmod\n"
            "import dan.tool as v1\n"
            "libmod.other()\nv1.render()\n"
        ),
        "lib/dan/__init__.py": "",
        "lib/dan/tool.py": "def render(): pass\ndef sync_all(): pass\ndef status(): pass\ndef plan(): pass\n",
        "consumer/pkg/use.py": "from dan.tool import sync_all, status, plan\n",
        "zone/zone.mk": "TOOL = share/zone.py\n",
        "teams/mortar.toml": 'command = "share/team.py"\n',
    }
    for name, text in sources.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    hook = teams_root / "team-x/w/.claude/settings.json"
    hook.parent.mkdir(parents=True)
    hook.write_text(json.dumps({"hooks": {"PreToolUse": [{"hooks": [{"command": str(repo / "lib/dan/libmod.py")}]}]}}))
    launchd_dir.mkdir()
    with (launchd_dir / "tool.plist").open("wb") as stream:
        plistlib.dump({"ProgramArguments": [str(repo / "bin/tool")]}, stream)
    manifest_path = repo / "manifest.toml"
    manifest_path.write_text(
        '[[lanes]]\nname = "a"\npath = "."\n'
        'owns = ["bin/tool", "lib/dan/libmod.py", "lib/dan/tool.py", "share/zone.py", "share/team.py"]\n'
        '[[lanes]]\nname = "b"\npath = "consumer"\nowns = []\n'
    )
    docs.mkdir(parents=True)
    return repo, manifest, list(sources), teams_root, launchd_dir, manifest_path, docs


@pytest.fixture
def owners_check(tmp_path):
    from owners_check import main

    manifests = {
        "matrix": (
            'orchestrator_owns = ["orchestrator", "shared"]\n'
            '[[lanes]]\nname = "zeta"\npath = "/v2/"\nowns = ["/pkg/", "/shared/", "single.py"]\n'
            '[[lanes]]\nname = "alpha"\npath = "."\nowns = ["pkg/deep/*.py", "lib/dan/landing/[!s]*"]\n'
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


@pytest.fixture
def pruning(tmp_path, cleanup_ports):
    from dan.buildq.prune import prune_reused_trees

    class Pruning:
        NOW = 1704067200
        OLD = NOW - 200000
        NEWER = NOW - 100000
        RECENT = NOW - 3600
        A = "0123456789abcdef"
        B = "fedcba9876543210"

        def __init__(self):
            self.ports = cleanup_ports
            self.cleanups = self.ports.cleanups
            self.fs = self.ports.files
            self.base = tmp_path
            self.root = self.base / "team space"
            self.tree = self.root / "land" / "itest"
            self.fs.ensure_folder(self.tree)
            self.manifest = self.base / "demo.toml"
            self.fs.write(self.manifest, f'worktree_root = "{self.root}"\n[land]\nenabled = true\nv55 = false\n')
            self.queue = self.base / "queue"
            self.fs.ensure_folder(self.queue)
            self.queued = Mock(return_value=set())
            self.runs = Mock(return_value=None)
            self.clones = Mock(return_value={"itest": self.tree})
            self.held = Mock(return_value=set())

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
                    ports=self.ports,
                )

        def copies(self, output):
            deps = self.tree / output / "debug" / "deps"
            self.fs.ensure_folder(deps)
            old = [deps / f"libfoo-{self.A}.rlib", deps / f"foo-{self.A}.d"]
            new = [deps / f"libfoo-{self.B}.rlib", deps / f"foo-{self.B}.d"]
            for paths, mtime in ((old, self.OLD), (new, self.NEWER)):
                for path, data in zip(paths, (b"abc", b"de")):
                    self.fs.write(path, data)
                    self.fs.set_times(path, (self.OLD, mtime))
            return old, new

    return Pruning()
