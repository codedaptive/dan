"""A real v5.5 team under history "ccwuji" for the land tests that drive land's commands end to end: cl, bin/codeteam-land
loaded once; pytestmark, the integration-group gate; Box, the team; and the fixture sandbox, a Box on the conftest's
ccwuji_sandbox (isolated XDG homes and git config; skipped when no usable ccwuji is on PATH).

The team's repo holds app/a.txt, app/b.txt, lib/l.txt, other/hidden.txt and README.md on main, pushed to a bare
origin, with integration and landing on main; its manifest names lanes app (deps lib) and lib, [land] v55 with
history "ccwuji" and root_files ["README.md"], and the environment its commands run in points CODETEAM_MANIFEST at it,
so share's history() answers ccwuji whatever its default.

A test file gets it with `sets_setup = importlib.import_module("land-v55-sets-setup")` and binds `sandbox =
sets_setup.sandbox`: pytest finds fixtures only in the test module and conftest. The runners also run this file as a
script, so importing it only defines names.
"""
import contextlib
import importlib
import io
import json
import os
import subprocess

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("land_v55_ccwuji_box", run=None, register=True)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")
SEED = {"app/a.txt": "app seed\n", "app/b.txt": "second app file\n", "lib/l.txt": "dependency\n",
        "other/hidden.txt": "excluded\n", "README.md": "root build input\n"}


class Box:
    """The team under root, its repo made by make_repo (conftest's ccwuji_sandbox) and seeded with SEED."""

    def __init__(self, root, make_repo):
        self.root = root
        self.repo = make_repo("Fixture", ["app", "lib", "other"], ["integration", "landing"], remote="remote.git")
        self.team = root / "team"
        self.land_dir = self.team / "land"
        self.manifest = root / "fixture.toml"
        stubs = root / "stub-bin"
        stubs.mkdir()
        (stubs / "tmutil").write_text("#!/bin/sh\nexit 0\n")
        (stubs / "tmutil").chmod(0o755)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("GIT_", "CODETEAM_", "HERDR_"))}
        self.env.update(CODETEAM_MANIFEST=str(self.manifest), CODETEAM_QUEUE_DIR=str(root / "build-queue"),
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0", LC_ALL="C",
                        GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@local",
                        GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@local",
                        PATH=f"{stubs}{os.pathsep}{os.environ.get('PATH', os.defpath)}")
        for name, text in SEED.items():
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", "seed")
        for branch in ("integration", "landing"):
            self.git("branch", "-f", branch, "HEAD")
        self.git("push", "-q", "origin", "main")
        self.manifest.write_text(f'''repo = {json.dumps(str(self.repo))}
base = "main"
integration = "integration"
worktree_root = {json.dumps(str(self.team))}
[[lanes]]
name = "app"
path = "app"
owns = ["app"]
deps = ["lib"]
[[lanes]]
name = "lib"
path = "lib"
[land]
v55 = true
history = "ccwuji"
root_files = ["README.md"]
seed_index = false
interface = false
notify = "true"
bob_notify = "true"
''')

    def run(self, argv, *, cwd=None, expected=0):
        result = subprocess.run([str(arg) for arg in argv], cwd=cwd or self.repo, env=self.env,
                                capture_output=True, text=True, stdin=subprocess.DEVNULL)
        assert result.returncode == expected, f"{argv}: expected {expected}, got {result.returncode}\n" \
                                              f"{result.stdout}{result.stderr}"
        return result

    def git(self, *args, cwd=None):
        return self.run(["git", *args], cwd=cwd)

    def land(self, *args, expected=0):
        """bin/codeteam-land's main on args in this process, with this team's environment."""
        stdout, stderr = io.StringIO(), io.StringIO()
        code = 0
        with pytest.MonkeyPatch.context() as patch, \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            for key in list(os.environ):
                patch.delenv(key)
            for key, value in self.env.items():
                patch.setenv(key, value)
            try:
                cl.main([str(self.manifest), *args])
            except SystemExit as exc:
                code = exc.code or 0
        result = subprocess.CompletedProcess([setup.LAND, self.manifest, *args], code,
                                             stdout.getvalue(), stderr.getvalue())
        assert code == expected, f"{args}: expected {expected}, got {code}\n{result.stdout}{result.stderr}"
        return result

    def cut(self, wo, *args):
        """wo-cut of request wo in app; its folder."""
        path = self.team / "wo" / "app" / wo
        assert self.land("wo-cut", "app", wo, "--goal", "goal", "--done", "done", *args).stdout == f"{path}\n"
        return path


@pytest.fixture
def sandbox(ccwuji_sandbox, tmp_path):
    _, _, _, make_repo = ccwuji_sandbox
    return Box(tmp_path, make_repo)
