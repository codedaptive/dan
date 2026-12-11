"""Setup shared by zone-tool's tests: the repo root, path-loaded bin scripts, patching zone-tool's globals, the
integration and validation gates, a fresh tree for `make warm`, a scratch git repo driven through the real CLI,
and plan trees. Past 150 lines because it is the one setup file the test folders share (small-files
rule 4)."""
import importlib.machinery
import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "share"), str(ROOT / "zone")]


def pytest_collection_modifyitems(items):
    """A test's kind is the deepest folder named unit, integration or validation below this folder (folder_kind):
    integration tests run only in the integration group, and validation tests only in the validation group, the
    group read by run_group.test_group(). Tests outside this folder are left alone."""
    from codeteam_folder_kind import folder_kind
    from zone_tool.run_group import test_group
    group = test_group()
    skips = {name: pytest.mark.skip(reason=f"{name} group only; run with CODETEAM_TEST_GROUP={name}")
             for name in ("integration", "validation") if name != group}
    for item in items:
        if not item.path.is_relative_to(HERE):
            continue
        kind = folder_kind(str(item.path.relative_to(HERE)))
        if kind in skips:
            item.add_marker(skips[kind])


def load(filename, name):
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / filename))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = previous


@pytest.fixture
def wuji_request(tmp_path, monkeypatch, request):
    """A real Wuji request folder in an isolated scratch git repository, made with the ccwuji on PATH."""
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    for key, value in {"HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
                       "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1"}.items():
        monkeypatch.setenv(key, value)
    options = getattr(request, "param", {})
    root_files = options.get("root_files", ["README"])
    paths = options.get("paths", "pkg")
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\nroot_files = [' +
                        ', '.join(f'"{name}"' for name in root_files) + ']\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    env = dict(os.environ)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", *map(str, args)], cwd=repo, env=env, check=True, capture_output=True, text=True)

    def wuji(*args, cwd=repo):
        return subprocess.run([str(binary), *map(str, args)], cwd=cwd, env=env, check=True,
                              capture_output=True, text=True)

    git("init", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    (repo / "pkg").mkdir()
    (repo / "docs").mkdir()
    (repo / "pkg/a.py").write_text("value = 1\n")
    (repo / "docs/guide.md").write_text("guide\n")
    (repo / "README").write_text("scratch\n")
    write_tree(repo, options.get("files", {}))
    git("add", ".")
    git("commit", "-m", "initial")
    git("branch", "integration")
    git("init", "--bare", tmp_path / "origin.git")
    git("remote", "add", "origin", tmp_path / "origin.git")
    git("push", "-u", "origin", "main")
    wuji("init", "--actor", "t", "--origin", "main", "--integration", "integration", "--remote", "origin",
         "--zone", f"pkg={paths}", *(word for name in root_files for word in ("--root-file", name)))
    wuji("folder", "zone", "pkg", tmp_path / "zones/pkg", "--actor", "t")
    folder = tmp_path / "wo/pkg/r1"
    wuji("folder", "request", "pkg", "r1", folder, "--paths", paths, "--actor", "t")
    return SimpleNamespace(folder=folder, repo=repo, env=env, wuji=wuji)


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def zt():
    return load("zone-tool", f"zone_tool_entry_{HERE.name}")


@pytest.fixture
def patch_zt(zt, monkeypatch):
    """patch_zt(name, value, modules=None): set `name` on the given modules, or, with none given, on the entry and
    on every zone_tool.* module that holds it (each module binds its own copy of an imported name)."""
    def patch(name, value, modules=None):
        if modules is None:
            monkeypatch.setattr(zt, name, value, raising=False)
            modules = [module for key, module in list(sys.modules.items())
                       if key.startswith("zone_tool.") and hasattr(module, name)]
        for module in modules:
            monkeypatch.setattr(module, name, value)
    return patch


def scratch_env(home):
    """The caller's environment without codeteam's, herdr's, git's, zone's and make's variables, git set up."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CODETEAM_", "HERDR_", "GIT_", "ZONE_"))
           and k not in ("GROUP", "MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "MAKEFILES", "DIR",
                         "PYTEST_ADDOPTS")}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               CODETEAM_QUEUE_DIR=str(home / "queue"), CODETEAM_BUILDQ="/nonexistent")
    return env


def run(args, cwd, env, check=False):
    return subprocess.run(args, cwd=cwd, env=env, check=check, capture_output=True, text=True)


@pytest.fixture
def warm_fresh_tree(root, tmp_path):
    """warm(zone) -> (repo, result): `make warm` in a fresh empty-commit repo; CODETEAM_ZONE=zone unless None."""
    def warm(zone):
        repo = tmp_path / "lane" / "fresh"
        repo.mkdir(parents=True)
        excluded = {
            "MAKEFILES", "MAKEFLAGS", "MAKELEVEL", "ZONE", "CODETEAM_ZONE", "WARM_BUILD",
            "WARM_DIRS", "WARM_FROM", "CODETEAM_EXCHANGE", "EXCHANGE", "CODETEAM_SWT",
        }
        env = {key: value for key, value in os.environ.items()
               if key not in excluded and not key.startswith("GIT_")}
        env.update(
            GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid",
            CODETEAM_SWT=str(tmp_path / "missing"), CODETEAM_HOME=str(root),
            ZONE_TOOL=str(root / "bin" / "zone-tool"), MAKEFILES=str(root / "zone" / "zone.mk"),
        )
        if zone is not None:
            env["CODETEAM_ZONE"] = zone
        for args in (["init", "-q"], ["commit", "--allow-empty", "-qm", "initial"]):
            subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True, text=True)
        return repo, subprocess.run(["make", "--no-print-directory", "warm"], cwd=repo, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return warm


@pytest.fixture
def cli_repo(tmp_path):
    """(repo, env, tool, git): a committed repo with pk/A and pk/B; tool runs bin/zone-tool there with env as it is
    at the call (group= sets GROUP); git returns its stripped output."""
    repo = tmp_path / "repo"
    (repo / "pk/A").mkdir(parents=True)
    (repo / "pk/B").mkdir()
    (repo / "pk/A/test_a.py").write_text("test\n")
    (repo / "pk/A/Package.swift").write_text("// package\n")
    (repo / "pk/B/test_b.py").write_text("test\n")
    env = scratch_env(tmp_path)

    def git(*args):
        return run(["git", *args], repo, env, check=True).stdout.strip()

    for args in (("init", "-q"), ("add", "."), ("commit", "-qm", "initial")):
        git(*args)

    def tool(*args, group=None):
        return run([str(ROOT / "bin/zone-tool"), *args], repo, dict(env, **({} if group is None else {"GROUP": group})))

    return repo, env, tool, git


@pytest.fixture
def caller_tmp(cli_repo, tmp_path):
    """cli_repo with a TMPDIR of its own for the caller, and test-one's children on this Python with no plugins."""
    folder = tmp_path / "caller-tmp"
    folder.mkdir()
    cli_repo[1].update(TMPDIR=str(folder), ZONE_CHECK="0", ZONE_PYTHON=sys.executable,
                       PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    return folder


@pytest.fixture
def lint_make(cli_repo, tmp_path):
    """(make, linter): make(target, DIR, ZONE_CHECK_CMD or None) through zone.mk in cli_repo, where dirty/ and later/
    hold what the linter flags and clean/ does not, and the repo's own `make check` prints its DIR."""
    repo, env, _, git = cli_repo
    write_tree(repo, {"dirty/x.rs": "LINT_ME\n", "clean/x.rs": "fine\n", "later/x.rs": "LINT_ME\n",
                      "Makefile": "check:\n\t@printf 'make check dir=%s\\n' \"$$DIR\"\n"})
    linter = write_tree(tmp_path, {"linter": "#!/bin/sh\nfiles=$(grep -rl LINT_ME \"$@\")\n"
                                             "[ -z \"$files\" ] && exit 0\necho 'warning: this looks wrong'\n"
                                             "printf '  --> %s:1:1\\n' \"$files\"\nexit 1\n"}) / "linter"
    linter.chmod(0o755)
    git("add", ".")
    git("commit", "-qm", "lint")
    env.update(MAKEFILES=str(ROOT / "zone" / "zone.mk"), ZONE_TOOL=str(ROOT / "bin" / "zone-tool"),
               PYTHONDONTWRITEBYTECODE="1", ZONE_TEST_ONE_CMD="true", ZONE_JOB_WAIT="0")
    env.pop("BASH_DEFAULT_TIMEOUT_MS", None)

    def make(target, directory, command):
        check = {} if command is None else {"ZONE_CHECK_CMD": command}
        return run(["make", "--no-print-directory", target, f"DIR={directory}"], repo, dict(env, **check))

    return make, shlex.quote(str(linter))


def write_tree(base, files):
    for rel, text in files.items():
        (base / rel).parent.mkdir(parents=True, exist_ok=True)
        (base / rel).write_text(text)
    return base


@pytest.fixture
def plan_tree(tmp_path):
    """Repo test folders (tests/...) and a zone's own kind folders (zone/tests/...), for test-one's plan."""
    return write_tree(tmp_path, dict.fromkeys((
        "tests/unit/land-a.py", "tests/unit/test_b.py", "tests/unit/conftest.py", "tests/unit/__init__.py",
        "tests/unit/c.sh", "tests/unit/notes.txt", "tests/integration/land-flow.py", "tests/integration/test_e2e.py",
        "tests/validation/land-docs.py", "tests/validation/test_rate.py", "tests/name_of.py", "tests/zone-guard.sh",
        "tests/run.sh", "zone/tests/test_tool.py", "zone/tests/guard.sh", "zone/tests/integration/land-alpha.py",
        "zone/tests/integration/test_flow.py", "zone/tests/integration/conftest.py", "zone/tests/unit/land-unit.py",
        "zone/tests/validation/land-docs.py", "zone/integration/land-not-kind.py",
        "zone/sub/tests/integration/land-deep.py"), ""))


@pytest.fixture
def kinds_tree(tmp_path):
    """A package's shell tests (one reads its group itself) beside the repo's unit and integration scripts."""
    return write_tree(tmp_path, {
        "pkg/tests/plain.sh": "echo ok\n",
        "pkg/tests/gated.sh": '[ "${CODETEAM_TEST_GROUP:-unit}" = validation ] || exit 0\n',
        "pkg/tests/run.sh": "echo manual\n", "pkg/tests/test_a.py": "def test_a(): pass\n",
        "tests/unit/land-a.py": "", "tests/integration/land-b.py": ""})
