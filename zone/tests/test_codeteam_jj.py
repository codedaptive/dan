"""share/codeteam_jj.py against a fake runner and a fake lock: the argv, env and order of its jj and git calls, the
results it reads from their output, and its refusals before a call. Real jj and Git:
zone/tests/integration/test_codeteam_jj_real.py and zone/tests/integration/test_codeteam_jj_*_real.py."""

import importlib.machinery
import importlib.util
from contextlib import contextmanager
from dataclasses import FrozenInstanceError
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
COMMITS = 'commit_id ++ "\\n"'
CHANGES = 'change_id ++ "\\n"'
STATUS = 'if(conflict, "conflicted", "clean") ++ "\\n"'
DETAILS = 'change_id ++ " " ++ commit_id ++ " " ++ ' + STATUS
FOLDERS = 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'
ACCESS_ERROR = ("Error: Cannot access workspace 'gone' directory\nCaused by: No such file or directory (os error 2)\n"
                "Hint: Use `jj workspace forget` to stop tracking a workspace without deleting files.\n")


def load_jj(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj.py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    sys.modules[name] = module
    try:
        loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


@pytest.fixture(autouse=True)
def configured_environment(tmp_path, monkeypatch):
    (tmp_path / "settings.toml").write_text("[user]\nname = 'test'\n")
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", str(tmp_path / "settings.toml"))
    monkeypatch.setenv("JJ_CONFIG", "must-be-overridden")


@pytest.fixture
def jj():
    return load_jj("codeteam_jj_under_test")


class FakeRunner:
    def __init__(self, version="jj 0.47.1\n", fail_command=None, events=None, responses=None):
        self.version = version
        self.fail_command = fail_command
        self.events = events if events is not None else []
        self.responses = responses if responses is not None else {}

    def __call__(self, argv, **kwargs):
        self.events.append(("run", list(argv), kwargs))
        if argv[0] == "/opt/homebrew/bin/git":
            command = argv[1:]
        else:
            assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
            assert argv[3] != "config"
            command = argv[3:]
        assert kwargs == call_event(argv, kwargs["cwd"])[2]
        assert kwargs["env"]["CODETEAM_JJ_TEST_MARKER"] == "preserved"
        assert kwargs["env"] is not os.environ
        if command == self.fail_command:
            return SimpleNamespace(returncode=7, stdout="", stderr="  operation failed \n")
        if command == ["--version"]:
            return SimpleNamespace(returncode=0, stdout=self.version, stderr="")
        response = self.responses.get(tuple(command), (0, "", ""))
        if isinstance(response, list):
            response = response.pop(0)
        code, stdout, stderr = response
        return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def fake_lock(events, blocked=()):
    @contextmanager
    def lock(path):
        events.append(("enter", path))
        try:
            yield path.name not in blocked
        finally:
            events.append(("exit", path))
    return lock


def call_event(argv, cwd):
    env = {**os.environ, "JJ_CONFIG": os.environ["CODETEAM_EXPECTED_CONFIG"]}
    if argv[0] == "/opt/homebrew/bin/jj":
        env["XDG_CONFIG_HOME"] = str(Path(os.environ["CODETEAM_EXPECTED_CONFIG"]).absolute().parent / "jj-config-home")
    return ("run", argv, {"cwd": str(cwd), "env": env,
                          "capture_output": True, "text": True, "stdin": subprocess.DEVNULL})


def jj_event(cwd, *args):
    return call_event(["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"', *args], cwd)


def git_event(cwd, *args):
    return call_event(["/opt/homebrew/bin/git", *args], cwd)


def steps(folder, lock, *items):
    """The expected events: "enter"/"exit" on lock, a ready event as is, any other tuple a jj call in folder."""
    return [(item, lock) if item in ("enter", "exit") else item if item[0] == "run" else jj_event(folder, *item)
            for item in items]


def log(revision, template):
    return ("log", "--no-graph", "-r", revision, "-T", template)


def place_read(change, origin):
    # The one jj log that rework and squash_out make to place a squash's commits against origin.
    return log(f"change_id({change})", f'commit_id ++ " " ++ if(self.contained_in("::{origin}"), "published", '
                                       f'if(self.contained_in("{origin}::"), "current", "behind")) ++ "\\n"')


def zit(tmp_path, key):
    return tmp_path / ".jj" / f"codeteam-zit-{key}.lock"


def opts(tmp_path, fake, **more):
    return {"config": tmp_path / "settings.toml", "run": fake, **more}


FULL_TEXT = (
    '[user]\nname = "Alice"\nemail = "alice@example.invalid"\n\n'
    '[snapshot]\nauto-update-stale = true\nmax-new-file-size = "16MiB"\nauto-track = "all() ~ root-glob:\\".test-record*\\""\n\n'
    '[git]\nabandon-unreachable-commits = false\n\n'
    '[ui]\neditor = "sh -c \'echo codeteam: jj has no editor for agents, give the message with -m >&2; exit 1\'"\n\n'
    '[revset-aliases]\n"immutable_heads()" = "present(trunk()) | tags() | bookmarks(exact:\\"main\\") | remote_bookmarks(exact:\\"main\\")"\n\n'
    '[merge-tools.union]\nprogram = "sh"\n'
    'merge-args = ["-c", \'git merge-file -p --union "$0" "$1" "$2" > "$3"\', "$left", "$base", "$right", "$output"]\n'
    'merge-tool-edits-conflict-markers = false\n'
)


@pytest.mark.parametrize("auto_track,expected", [
    pytest.param((), FULL_TEXT, id="no-globs"),
    pytest.param(["zone/**", "share/*.py"], FULL_TEXT.replace(
        'auto-track = "all() ~ root-glob:\\".test-record*\\""',
        'auto-track = "(glob:\\"zone/**\\" | glob:\\"share/*.py\\") ~ root-glob:\\".test-record*\\""',
    ), id="with-globs"),
])
def test_config_text_full_text(jj, auto_track, expected):
    assert jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark="main",
                          auto_track=auto_track) == expected


@pytest.mark.parametrize("base,alias", [
    pytest.param('a"b\\c', r'present(trunk()) | tags() | bookmarks(exact:"a\"b\\c") | remote_bookmarks(exact:"a\"b\\c")', id="quote-backslash"),
    pytest.param("x\x00\x1f\x7fy", r'present(trunk()) | tags() | bookmarks(exact:"x\x00\x1f\x7fy") | remote_bookmarks(exact:"x\x00\x1f\x7fy")', id="controls"),
])
def test_config_text_base_changes_only_alias(jj, base, alias):
    text = jj.config_text(user_name="Alice", user_email="alice@example.invalid", base_bookmark=base)
    assert tomllib.loads(text)["revset-aliases"]["immutable_heads()"] == alias

    def others(lines):
        return [line for line in lines.splitlines() if not line.startswith('"immutable_heads()"')]
    assert others(text) == others(FULL_TEXT)


@pytest.mark.parametrize("base,error,match", [
    pytest.param({"base_bookmark": ""}, ValueError, "base bookmark", id="empty"),
    pytest.param({}, TypeError, "base_bookmark", id="missing"),
])
def test_config_text_invalid_base(jj, base, error, match):
    with pytest.raises(error, match=match):
        jj.config_text(user_name="Alice", user_email="alice@example.invalid", **base)


@pytest.mark.parametrize("output,expected,old_version", [
    pytest.param("jj 0.48.0-abc123\n", (0, 48, 0), None, id="suffix"),
    pytest.param("jj 0.100.0\n", (0, 100, 0), None, id="large-minor"),
    pytest.param("jj 0.47.0\n", None, "0.47.0", id="old-patch"),
    pytest.param("jj 0.46.9\n", None, "0.46.9", id="old-minor"),
    pytest.param("garbage", None, None, id="unparseable"),
])
def test_require_version(jj, tmp_path, output, expected, old_version):
    fake = FakeRunner(version=output)
    if expected is None:
        with pytest.raises(jj.JjError) as error:
            jj.require_version(tmp_path, **opts(tmp_path, fake))
        if old_version:
            assert old_version in str(error.value)
            assert "0.47.1" in str(error.value)
    else:
        assert jj.require_version(tmp_path, **opts(tmp_path, fake)) == expected
    assert fake.events == steps(tmp_path, None, ("--version",))


def test_missing_cwd_becomes_jj_error_naming_folder(jj, tmp_path):
    def missing(argv, **kwargs):
        raise FileNotFoundError("missing")

    with pytest.raises(jj.JjError) as error:
        jj.require_version(tmp_path / "missing", **opts(tmp_path, missing))
    assert "no folder" in str(error.value)
    assert str(tmp_path / "missing") in str(error.value)


def test_default_runner_is_resolved_at_call_time(jj, tmp_path, monkeypatch):
    fake = FakeRunner()
    monkeypatch.setattr(subprocess, "run", fake)
    assert jj.require_version(tmp_path, config=tmp_path / "settings.toml") == (0, 47, 1)
    assert fake.events == steps(tmp_path, None, ("--version",))


@pytest.mark.parametrize("jj_kind,options,created,commands", [
    pytest.param("mkdir", {"base": "trunk", "remote": "upstream"}, False,
                 [("bookmark", "track", "trunk@upstream")], id="existing-repo-custom-remote"),
    pytest.param("touch", {"base": "main"}, True,
                 [("git", "init", "--colocate"), ("bookmark", "track", "main@origin")], id="jj-file-is-no-repo"),
])
def test_setup_repo(jj, tmp_path, jj_kind, options, created, commands):
    getattr(tmp_path / ".jj", jj_kind)()
    fake = FakeRunner()
    assert jj.setup_repo(tmp_path, **opts(tmp_path, fake), **options) is created
    assert fake.events == steps(tmp_path, None, ("--version",), *commands)


def row(id, call, error=ValueError, pattern=None, repo="dir", config="ok"):
    return pytest.param(repo, config, call, error, pattern, id=id)


NO_REPO = "^no jj repository at {repo}$"
FOLDER_CALLS = {
    "version": lambda c, **kw: c.jj.require_version(c.p, **kw),
    "setup": lambda c, **kw: c.jj.setup_repo(c.p, base="main", **kw),
    "zone": lambda c, **kw: c.jj.add_zone_folder(c.p, c.p / "folder", "name", "zone", ["src"], **kw),
    "request": lambda c, **kw: c.jj.add_request_folder(c.p, c.p / "zone", c.p / "folder", "name", "zone", ["src"], **kw),
    "remove": lambda c, **kw: c.jj.remove_folder(c.p, "name", **kw),
}
CONFIG_CALLS = {
    **FOLDER_CALLS,
    "squash_out": lambda c, **kw: c.jj.squash_out(c.p, c.p / "zone", "origin", "zone-a", **kw),
    "resolve_revision": lambda c, **kw: c.jj.resolve_revision(c.p, "revision", **kw),
    "put_folder_on": lambda c, **kw: c.jj.put_folder_on(c.p, "revision", **kw),
}
REFUSALS = [
    *[row(f"{name}-config-keyword-required", call, TypeError, "'config'", repo="none", config="none")
      for name, call in CONFIG_CALLS.items()],
    # add_request_folder hands jj teams straight to _add_folder, as add_zone_folder does, so the zone rows prove both.
    *[row(f"{name}-config-absent", call, "JjError", "^no jj config at {config}$", config="absent")
      for name, call in FOLDER_CALLS.items() if name != "request"],
    row("version-config-dir", FOLDER_CALLS["version"], "JjError", "^no jj config at {config}$", config="dir"),
    row("union-config-absent", lambda c, **kw: c.jj.union_paths(c.p, ["DECISIONS.md"], **kw), "JjError",
        "^no jj config at {config}$", config="absent"),
    row("zone-no-paths", lambda c, **kw: c.jj.add_zone_folder(c.p, c.p / "folder", "name", "zone", [], **kw), repo="none"),
    *[row(f"zone-repo-{repo}", FOLDER_CALLS["zone"], "JjError", NO_REPO, repo=repo) for repo in ("none", "file")],
    row("zone-no-name", lambda c, **kw: c.jj.add_zone_folder(
        c.p, c.p / "folder", "", "zone-a", ["src"], lock=c.lock, **kw), pattern="^a folder name is required$"),
    row("remove-no-name", lambda c, **kw: c.jj.remove_folder(c.p, "", **kw), repo="none"),
    row("zit-lock-no-zone", lambda c, **kw: c.jj.zit_lock(c.p, "", lock=c.lock).__enter__(),
        pattern="^a zone name is required$", repo="none"),
    *[row(f"zit-lock-repo-{repo}", lambda c, **kw: c.jj.zit_lock(c.p, "zone-a", lock=c.lock).__enter__(), "JjError",
          NO_REPO, repo=repo) for repo in ("none", "file")],
    row("squash-out-no-origin", lambda c, **kw: c.jj.squash_out(c.p, c.p / "zone", "", "", **kw),
        pattern="^an origin revision is required$", repo="none"),
    row("squash-out-no-zone", lambda c, **kw: c.jj.squash_out(c.p, c.p / "zone", "origin", "", **kw),
        pattern="^a zone name is required$", repo="none"),
    row("resolve-revision-empty", lambda c, **kw: c.jj.resolve_revision(c.p, "", **kw), pattern="^a revision is required$"),
    row("put-folder-on-empty", lambda c, **kw: c.jj.put_folder_on(c.p, "", **kw), pattern="^a revision is required$"),
    row("join-no-request", lambda c, **kw: c.jj.join(c.p, c.p / "request", "", "zone-a", lock=c.lock, **kw),
        pattern="^a request revision is required$"),
    row("join-no-zone", lambda c, **kw: c.jj.join(c.p, c.p / "request", "@-", "", lock=c.lock, **kw),
        pattern="^a zone name is required$"),
    row("join-repo-none", lambda c, **kw: c.jj.join(c.p, c.p / "request", "@-", "zone-a", lock=c.lock, **kw),
        "JjError", NO_REPO, repo="none"),
    row("squash-no-origin", lambda c, **kw: c.jj.squash(c.p, c.p / "zone", "", "zone-a", "squash", lock=c.lock, **kw),
        pattern="^an origin revision is required$"),
    row("squash-no-zone", lambda c, **kw: c.jj.squash(c.p, c.p / "zone", "origin", "", "squash", lock=c.lock, **kw),
        pattern="^a zone name is required$"),
    row("squash-no-message", lambda c, **kw: c.jj.squash(c.p, c.p / "zone", "origin", "zone-a", "", lock=c.lock, **kw),
        pattern="^a squash message is required$"),
    row("squash-repo-none", lambda c, **kw: c.jj.squash(
        c.p, c.p / "zone", "origin", "zone-a", "squash", lock=c.lock, **kw), "JjError", NO_REPO, repo="none"),
    row("show-no-change", lambda c, **kw: c.jj.show(c.p, "", **kw), pattern="^a change ID is required$"),
    row("unchanged-no-change", lambda c, **kw: c.jj.unchanged_since(c.p, "", "approved", **kw),
        pattern="^a change ID is required$"),
    row("unchanged-no-approved", lambda c, **kw: c.jj.unchanged_since(c.p, "change", "", **kw),
        pattern="^an approved commit ID is required$"),
    *[row(f"{name}-no-{missing}", lambda c, name=name, args=args, **kw: getattr(c.jj, name)(
        *([c.p] if name == "would_merge" else [c.p, c.p / "integration"]), *args, **kw), pattern=f"^{message}$")
      for name in ("would_merge", "land") for missing, args, message in (
          ("integration", ("", "squash", "land"), "an integration revision is required"),
          ("squash", ("integration", "", "land"), "a squash revision is required"),
          ("message", ("integration", "squash", ""), "a merge message is required"))],
    row("rework-no-origin", lambda c, **kw: c.jj.rework(c.p, c.p / "zone", "", "zone-a", **kw),
        pattern="^an origin revision is required$", repo="none"),
    row("rework-no-zone", lambda c, **kw: c.jj.rework(c.p, c.p / "zone", "main", "", **kw),
        pattern="^a zone name is required$", repo="none"),
    row("rework-repo-none", lambda c, **kw: c.jj.rework(c.p, c.p / "zone", "main", "zone-a", **kw), "JjError",
        NO_REPO, repo="none"),
    *[row(f"rework-message-{id}", lambda c, message=message, **kw: c.jj.rework(
        c.p, c.p / "zone", "main", "zone-a", lock=c.lock, message=message, **kw),
        pattern="^a rework message must not be empty$", repo="none")
      for id, message in (("empty", ""), ("spaces", "   "))],
    row("rework-message-empty-no-origin", lambda c, **kw: c.jj.rework(
        c.p, c.p / "zone", "", "", lock=c.lock, message="", **kw), pattern="^an origin revision is required$", repo="none"),
    row("rework-message-empty-no-zone", lambda c, **kw: c.jj.rework(
        c.p, c.p / "zone", "main", "", lock=c.lock, message="", **kw), pattern="^a zone name is required$", repo="none"),
    row("reset-no-integration", lambda c, **kw: c.jj.reset_integration(c.p, "", "main", **kw)),
    row("reset-no-origin", lambda c, **kw: c.jj.reset_integration(c.p, "integration", "", **kw)),
    row("publish-no-base", lambda c, **kw: c.jj.publish(c.p, "", "integration", "old", **kw)),
    row("publish-no-integration", lambda c, **kw: c.jj.publish(c.p, "main", "", "old", **kw)),
    row("publish-no-expected", lambda c, **kw: c.jj.publish(c.p, "main", "integration", "", **kw)),
    row("move-no-origin", lambda c, **kw: c.jj.move_zones(c.p, "", {"zone/a": "a"}, **kw),
        pattern="^an origin revision is required$"),
    row("move-no-zone", lambda c, **kw: c.jj.move_zones(c.p, "main", {"": "a"}, **kw),
        pattern="^a zone name is required$"),
]


@pytest.mark.parametrize("repo,config,call,error,pattern", REFUSALS)
def test_refused_before_any_call(jj, tmp_path, monkeypatch, repo, config, call, error, pattern):
    if repo != "none":
        getattr(tmp_path / ".jj", "mkdir" if repo == "dir" else "touch")()
    events = []
    monkeypatch.setattr(jj, "_exclusive", fake_lock(events))
    kw = {"run": FakeRunner(events=events)}
    if config != "none":
        kw["config"] = tmp_path / ("settings.toml" if config == "ok" else "absent-config")
    if config == "dir":
        kw["config"].mkdir()
    if pattern:
        pattern = pattern.format(repo=re.escape(str(tmp_path)), config=re.escape(str(kw.get("config"))))
    with pytest.raises(getattr(jj, error) if isinstance(error, str) else error, match=pattern):
        call(SimpleNamespace(jj=jj, p=tmp_path, lock=fake_lock(events)), **kw)
    assert events == []


@pytest.mark.parametrize("operation", ["setup", "zone", "remove"])
def test_operations_reject_old_jj_before_mutation(jj, tmp_path, operation):
    (tmp_path / ".jj").mkdir()
    fake = FakeRunner(version="jj 0.47.0\n")
    with pytest.raises(jj.JjError):
        FOLDER_CALLS[operation](SimpleNamespace(jj=jj, p=tmp_path), **opts(tmp_path, fake))
    assert fake.events == steps(tmp_path, None, ("--version",))


@pytest.mark.parametrize("kind", ["zone", "request"])
@pytest.mark.parametrize("failed", ["workspace", "sparse"])
def test_add_failure_reports_command_and_releases_lock(jj, tmp_path, kind, failed):
    (tmp_path / ".jj").mkdir()
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    workspace = ["workspace", "add", str(folder), "--name", "name", "-r", "zone", "--sparse-patterns", "empty"]
    sparse = ["sparse", "set", "--add", "src"]
    events = []
    fake = FakeRunner(fail_command=workspace if failed == "workspace" else sparse, events=events)
    options = opts(tmp_path, fake, lock=fake_lock(events))
    with pytest.raises(jj.JjError) as error:
        if kind == "zone":
            jj.add_zone_folder(tmp_path, folder, "name", "zone", ["src"], **options)
        else:
            jj.add_request_folder(tmp_path, zone_folder, folder, "name", "zone", ["src"], **options)
    assert all(token in str(error.value) for token in (" ".join((workspace if failed == "workspace" else sparse)[:2]),
                                                        "7", "operation failed"))
    lock = tmp_path / ".jj" / "codeteam-folder-add.lock"
    expected = [jj_event(tmp_path, "--version"), ("enter", lock),
                jj_event(tmp_path if kind == "zone" else zone_folder, *workspace)]
    if failed == "sparse":
        expected.append(jj_event(folder, *sparse))
    assert events == [*expected, ("exit", lock)]


@pytest.mark.parametrize("name,fail,root,calls,tokens", [
    pytest.param("obsolete", "remove", None, ["remove"], ("workspace remove", "7", "operation failed"), id="remove-fails"),
    pytest.param("gone", None, (0, "present\n", ""), ["remove", "root"], ("workspace remove", "Cannot access workspace"),
                 id="access-error-root-present"),
    pytest.param("nosuch", None, (1, "", "Error: No such workspace: nosuch\n"), ["remove", "root"],
                 ("workspace remove", "Cannot access workspace"), id="access-error-root-lookup-fails"),
    pytest.param("gone", None, (0, " \n", ""), ["remove", "root"], ("workspace remove", "Cannot access workspace"),
                 id="access-error-empty-root"),
    pytest.param("gone", "forget", (0, "{folder}\n", "Warning: Cannot access workspace path: {folder}\n"),
                 ["remove", "root", "forget"], ("workspace forget",), id="gone-forget-fails"),
    pytest.param("gone", "git", (0, "{folder}\n", "Warning: Cannot access workspace path: {folder}\n"),
                 ["remove", "root", "forget", "git"], ("gone", "forgot", "worktree remove", "operation failed"),
                 id="gone-git-fails"),
])
def test_remove_folder_failures(jj, tmp_path, name, fail, root, calls, tokens):
    (tmp_path / "present").mkdir()
    folder = tmp_path / "gone"
    commands = {"remove": ("workspace", "remove", name), "root": ("workspace", "root", "--name", name),
                "forget": ("workspace", "forget", name), "git": ("worktree", "remove", str(folder))}
    responses = {}
    if root:
        responses = {commands["remove"]: (1, "", ACCESS_ERROR),
                     commands["root"]: tuple(part.format(folder=folder) if isinstance(part, str) else part for part in root)}
    fake = FakeRunner(fail_command=list(commands[fail]) if fail else None, responses=responses)
    with pytest.raises(jj.JjError) as error:
        jj.remove_folder(tmp_path, name, **opts(tmp_path, fake))
    assert fake.events == [jj_event(tmp_path, "--version"), *[
        git_event(tmp_path, *commands[call]) if call == "git" else jj_event(tmp_path, *commands[call]) for call in calls]]
    assert all(token in str(error.value) for token in tokens)


def test_import_does_not_start_processes(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("process started during import")

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(subprocess, "Popen", fail)
    assert load_jj("codeteam_jj_import_test").JJ == "/opt/homebrew/bin/jj"


def test_zit_lock_quoted_path_and_exit_on_exception(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    events = []
    with pytest.raises(RuntimeError, match="^body$"):
        with jj.zit_lock(tmp_path, "team/zone-a", lock=fake_lock(events)):
            events.append("body")
            raise RuntimeError("body")
    lock = zit(tmp_path, "team%2Fzone-a")
    assert events == [("enter", lock), "body", ("exit", lock)]


def test_result_dataclasses_are_frozen_and_equal(jj):
    result = jj.JoinResult("conflicted", {"aaa111": ("a.py",)})
    assert result == jj.JoinResult(status="conflicted", conflicts={"aaa111": ("a.py",)})
    assert jj.Squash("change", "commit", True) == jj.Squash(change_id="change", commit_id="commit", conflicted=True)
    assert jj.MergeCheck(False, ("a.py",)) == jj.MergeCheck(clean=False, paths=("a.py",))
    for frozen, field, value in ((result, "status", "joined"), (jj.Squash("change", "commit", False), "conflicted", True),
                                 (jj.MergeCheck(True, ()), "clean", False)):
        with pytest.raises(FrozenInstanceError):
            setattr(frozen, field, value)


@pytest.fixture
def widen_environment(jj, tmp_path, monkeypatch):
    monkeypatch.setattr(jj.os, "environ", {
        "CODETEAM_JJ_TEST_MARKER": "preserved",
        "CODETEAM_EXPECTED_CONFIG": str(tmp_path / "settings.toml"),
    })


@pytest.mark.parametrize("listing,paths,added,command", [
    pytest.param("crates/oplog\n", ["crates/oplog", "crates/gitio", "Cargo.toml", "Makefile", "scripts"],
                 ("crates/gitio", "Cargo.toml", "Makefile", "scripts"),
                 ("sparse", "set", "--add", "crates/gitio", "--add", "Cargo.toml", "--add", "Makefile", "--add", "scripts"), id="missing-in-order"),
    pytest.param("  crates  \n Cargo.toml \n", [" crates/ ", "Cargo.toml/"], (), None, id="normalize-both"),
])
def test_widen_folder(jj, tmp_path, widen_environment, listing, paths, added, command):
    fake = FakeRunner(responses={("--ignore-working-copy", "sparse", "list"): (0, listing, "")})
    assert jj.widen_folder(tmp_path, paths, **opts(tmp_path, fake)) == added
    commands = [("--version",), ("--ignore-working-copy", "sparse", "list"), *([command] if command else [])]
    assert fake.events == steps(tmp_path, None, *commands)


@pytest.mark.parametrize("version,fail_command,list_response,commands,match", [
    pytest.param("jj 0.47.1\n", ["sparse", "set", "--add", "scripts"], (0, "", ""),
                 [("--version",), ("--ignore-working-copy", "sparse", "list"), ("sparse", "set", "--add", "scripts")],
                 "operation failed", id="set-fails"),
    pytest.param("jj 0.47.1\n", None, (7, "", "operation failed"),
                 [("--version",), ("--ignore-working-copy", "sparse", "list")], "operation failed", id="list-fails"),
    pytest.param("jj 0.47.0\n", None, (0, "", ""), [("--version",)], None, id="old-version"),
])
def test_widen_folder_failure(jj, tmp_path, widen_environment, version, fail_command, list_response, commands, match):
    fake = FakeRunner(version=version, fail_command=fail_command,
                      responses={("--ignore-working-copy", "sparse", "list"): list_response})
    with pytest.raises(jj.JjError, match=match):
        jj.widen_folder(tmp_path, ["scripts"], **opts(tmp_path, fake))
    assert fake.events == steps(tmp_path, None, *commands)


JOIN_OWN = log("zone-a..@-", COMMITS)
JOIN_DIVERGED = log("@-..zone-a", COMMITS)
JOIN_EVOLOG = ("evolog", "-r", "::zone-a ~ ::@-", "--no-graph", "-T", 'commit.commit_id() ++ "\\n"')
JOIN_ZONE = log("::zone-a ~ ::@-", COMMITS)
JOIN_SCAN = log("zone-a..@-", 'if(conflict, commit_id ++ "\\n")')
JOIN_REBASE = ("rebase", "-b", "@-", "-o", "zone-a")
JOIN_READS = (("--version",), "enter", JOIN_OWN, JOIN_DIVERGED, JOIN_EVOLOG, JOIN_ZONE)


# The clean, rebased, conflicted, predecessor-dropping and source outcomes are proven on real jj:
# zone/tests/integration/test_codeteam_jj_real.py and test_codeteam_jj_join_*_real.py.
@pytest.mark.parametrize("diverged,scan,fail,outcome,source,expected_conflicts,calls", [
    pytest.param("c0ffee\n", "", "rebase", "operation failed", None, None, [*JOIN_READS, JOIN_REBASE, "exit"],
                 id="rebase-fails"),
    pytest.param("", "aaa111\n", "unparseable", "unrecognized output", None, None,
                 [*JOIN_READS, JOIN_SCAN, ("resolve", "--list", "-r", "aaa111"), "exit"], id="unparseable-resolve-line"),
    pytest.param("", "aaa111\nbbb222\n", None, "moved", "abc123", {
        "aaa111": ("DECISIONS.md", "zone a/b c.py"), "bbb222": ("zone_a/a.py",),
    }, [
        ("--version",), "enter", ("rebase", "-s", "roots((abc123:: & ::@-) ~ ::zone-a)", "-o", "zone-a"), JOIN_SCAN,
        ("resolve", "--list", "-r", "aaa111"), ("resolve", "--list", "-r", "bbb222"), "exit",
    ], id="source-conflicts-moved"),
])
def test_join(jj, tmp_path, diverged, scan, fail, outcome, source, expected_conflicts, calls):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "request"
    events = []
    fake = FakeRunner(events=events, fail_command=list(JOIN_REBASE) if fail == "rebase" else None, responses={
        JOIN_OWN: (0, "aabbcc\n", ""), JOIN_DIVERGED: (0, diverged, ""), JOIN_SCAN: (0, scan, ""),
        ("resolve", "--list", "-r", "aaa111"): (0, "unrecognized output\n" if fail else
                                                "DECISIONS.md    2-sided conflict\nzone a/b c.py    3-sided conflict including 1 deletion\n", ""),
        ("resolve", "--list", "-r", "bbb222"): (0, "zone_a/a.py    2-sided conflict\n", ""),
    })
    kwargs = opts(tmp_path, fake, lock=fake_lock(events))
    if source is not None:
        kwargs["source"] = source
    if fail:
        with pytest.raises(jj.JjError, match=outcome):
            jj.join(tmp_path, folder, "@-", "zone-a", **kwargs)
    else:
        result = jj.join(tmp_path, folder, "@-", "zone-a", **kwargs)
        assert result == jj.JoinResult(outcome, expected_conflicts)
        assert list(result.conflicts) == list(expected_conflicts)
    assert events == steps(folder, zit(tmp_path, "zone-a"), *calls)


CREATED = "Created new commit wuoxstor 9c557ab6 (empty) squash\n"


@pytest.mark.parametrize("word,stale,created_on", [
    pytest.param("conflicted", False, "stderr", id="conflicted"),
    pytest.param("clean", True, "stderr", id="clean-over-stale-record"),
    pytest.param("clean", False, "stdout", id="created-line-on-stdout"),
])
def test_squash_creates_commit_and_records_full_change(jj, tmp_path, word, stale, created_on):
    (tmp_path / ".jj").mkdir()
    state = tmp_path / ".jj" / "codeteam-squash-team%2Fzone-a"
    carried = tmp_path / ".jj" / "codeteam-carried-team%2Fzone-a"
    if stale:
        state.write_text("oldchange\n")
        carried.write_text("olderoriginal\nfirstoriginal\n")
    folder = tmp_path / "zone"
    events = []
    work = log("origin..team/zone-a", COMMITS)
    tip = log("team/zone-a", COMMITS)
    new = ("new", "origin", "--no-edit", "-m", "squash")
    fake = FakeRunner(events=events, responses={
        work: (0, "c0ffee\n", ""),
        log("origin..team/zone-a", 'change_id ++ " " ++ commit_id ++ "\\n"'): (0, "firstoriginal c1\nsecondoriginal c2\n", ""),
        tip: (0, "beef01\n", ""),
        new: (0, CREATED, "") if created_on == "stdout" else (0, "", CREATED),
        log("wuoxstor", DETAILS): (0, f"wuoxstorqmysrksmzztlsyskztssszqq 9c557ab6 {word}\n", ""),
    })
    assert jj.squash(tmp_path, folder, "origin", "team/zone-a", "squash", **opts(tmp_path, fake, lock=fake_lock(events))) == \
        jj.Squash("wuoxstorqmysrksmzztlsyskztssszqq", "9c557ab6", word == "conflicted")
    assert state.read_text() == "wuoxstorqmysrksmzztlsyskztssszqq\n"
    commit_record = tmp_path / ".jj" / "codeteam-commit-team%2Fzone-a"
    assert commit_record.exists() and commit_record.read_text() == "wuoxstorqmysrksmzztlsyskztssszqq 9c557ab6\n"
    assert events == steps(folder, zit(tmp_path, "team%2Fzone-a"), ("--version",), "enter",
                           *([place_read("oldchange", "origin")] if stale else []), work, tip, new,
                           ("duplicate", "origin..team/zone-a", "--onto", "wuoxstor"),
                           ("squash", "--from", "wuoxstor+::", "--into", "wuoxstor", "-u"), log("wuoxstor", DETAILS),
                           log("origin..team/zone-a", 'change_id ++ " " ++ commit_id ++ "\\n"'),
                           ("bookmark", "set", "team/zone-a", "-r", "wuoxstor", "--allow-backwards"), ("new", "wuoxstor"),
                           ("abandon", "--retain-bookmarks", "(origin..beef01) ~ ::working_copies()"), "exit")
    assert carried.read_text() == ("olderoriginal\nfirstoriginal\n" if stale else "") + "firstoriginal c1\nsecondoriginal c2\n"


@pytest.mark.parametrize("case,tokens", [
    pytest.param("nothing", ("zone zone-a has nothing to squash since origin",), id="nothing-to-squash"),
    pytest.param("squash-fails", ("operation failed",), id="squash-fails-abandons-new-commit"),
    pytest.param("unreadable-new", ("it was left in place", "unreadable"), id="unreadable-new-not-abandoned"),
    pytest.param("unreadable-read-back", ("wuoxstorfull", "9c557ab6", "left in wuoxstor"), id="unreadable-read-back"),
])
def test_squash_failure_leaves_no_record(jj, tmp_path, case, tokens):
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "zone"
    events = []
    work = log("origin..zone-a", COMMITS)
    tip = log("zone-a", COMMITS)
    new = ("new", "origin", "--no-edit", "-m", "squash")
    duplicate = ("duplicate", "origin..zone-a", "--onto", "wuoxstor")
    squash = ("squash", "--from", "wuoxstor+::", "--into", "wuoxstor", "-u")
    fake = FakeRunner(events=events, fail_command=list(squash) if case == "squash-fails" else None, responses={
        work: (0, "" if case == "nothing" else "c0ffee\n", ""),
        tip: (0, "c0ffee\n", ""),
        new: (0, "", "unreadable\n" if case == "unreadable-new" else CREATED),
        log("wuoxstor", DETAILS): (0, "wuoxstorfull 9c557ab6\n", ""),
    })
    with pytest.raises(jj.JjError) as caught:
        jj.squash(tmp_path, folder, "origin", "zone-a", "squash", **opts(tmp_path, fake, lock=fake_lock(events)))
    assert all(token in str(caught.value) for token in tokens)
    calls = {"nothing": [], "unreadable-new": [tip, new], "squash-fails": [tip, new, duplicate, squash, ("abandon", "wuoxstor::")],
             "unreadable-read-back": [tip, new, duplicate, squash, log("wuoxstor", DETAILS)]}[case]
    assert events == steps(folder, zit(tmp_path, "zone-a"), ("--version",), "enter", work, *calls, "exit")
    assert not (tmp_path / ".jj" / "codeteam-squash-zone-a").exists()
    assert not (tmp_path / ".jj" / "codeteam-carried-zone-a").exists()


@pytest.mark.parametrize("approved,command", [(None, ("show", "change")), ("approved", ("interdiff", "--from", "approved", "--to", "change"))])
def test_show_returns_unchanged_output(jj, tmp_path, approved, command):
    fake = FakeRunner(responses={command: (0, "diff\n\n", "")})
    assert jj.show(tmp_path, "change", approved=approved, **opts(tmp_path, fake)) == "diff\n\n"
    assert fake.events == steps(tmp_path, None, ("--version",), command)


def test_unchanged_since_only_blank_interdiff(jj, tmp_path):
    interdiff = ("interdiff", "--from", "approved", "--to", "change")
    fake = FakeRunner(responses={interdiff: (0, " \n\t", "")})
    assert jj.unchanged_since(tmp_path, "change", "approved", **opts(tmp_path, fake)) is True
    assert fake.events == steps(tmp_path, None, ("--version",), interdiff)


MERGE_NEW = ("new", "integration", "squash", "--no-edit", "-m", "land")
MERGE_STATUS = log("vsmvyqlr", STATUS)


@pytest.mark.parametrize("created,status,tokens,calls", [
    pytest.param((0, "", "Created new commit vsmvyqlr c4964b69 (conflict) (empty) land\n"), "invalid\n",
                 (), [MERGE_STATUS, ("abandon", "vsmvyqlr")], id="invalid-status-abandons"),
    pytest.param((0, "", "odd output naming vsmvyqlr\n"), "",
                 ("it was left in place", "odd output naming vsmvyqlr"), [], id="unreadable-new-not-abandoned"),
])
def test_would_merge_never_moves_a_bookmark(jj, tmp_path, created, status, tokens, calls):
    fake = FakeRunner(responses={MERGE_NEW: created, MERGE_STATUS: (0, status, "")})
    with pytest.raises(jj.JjError) as caught:
        jj.would_merge(tmp_path, "integration", "squash", "land", **opts(tmp_path, fake))
    assert all(token in str(caught.value) for token in tokens)
    assert fake.events == steps(tmp_path, None, ("--version",), MERGE_NEW, *calls)
    assert all("bookmark" not in event[1][3:] for event in fake.events)


@pytest.mark.parametrize("paths,output,fail,expected", [
    pytest.param([], "", False, (), id="empty"),
    pytest.param(["sub dir/x_CHANGELOG.md", "DECISIONS.md", "shared.txt"],
                 "sub dir/x_CHANGELOG.md\0merge\0union\0DECISIONS.md\0merge\0union\0shared.txt\0merge\0unspecified\0", False,
                 ("sub dir/x_CHANGELOG.md", "DECISIONS.md"), id="ordered"),
    pytest.param(["DECISIONS.md"], "DECISIONS.md\0merge\0", False, None, id="missing-value"),
    pytest.param(["DECISIONS.md"], "DECISIONS.md\0other\0union\0", False, None, id="wrong-attribute"),
    pytest.param(["DECISIONS.md"], "DECISIONS.md\0merge\0union", False, None, id="missing-terminator"),
    pytest.param(["DECISIONS.md"], "", True, "^git check-attr -z exited 7: operation failed$", id="git-fails"),
])
def test_union_paths(jj, tmp_path, paths, output, fail, expected):
    command = ("check-attr", "-z", "merge", "--", *paths)
    fake = FakeRunner(responses={command: (0, output, "")}, fail_command=list(command) if fail else None)
    if expected is None or isinstance(expected, str):
        with pytest.raises(jj.JjError, match=expected):
            jj.union_paths(tmp_path, paths, **opts(tmp_path, fake))
    else:
        assert jj.union_paths(tmp_path, paths, **opts(tmp_path, fake)) == expected
    assert fake.events == ([git_event(tmp_path, *command)] if paths else [])


def rework_reads(zone):
    return (place_read("nxrrlxty", "main"), log(f"nxrrlxty..{zone}", COMMITS),
            log("nxrrlxty:: & working_copies() ~ @", FOLDERS))


def test_rework_refuses_open_folder(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    record = tmp_path / ".jj" / "codeteam-squash-zone%2Fa"
    record.write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    events = []
    place, work, open_folders = rework_reads("zone/a")
    fake = FakeRunner(events=events, responses={place: (0, "c0ffee current\n", ""), work: (0, "01c62237\n", ""),
                                                 open_folders: (0, "WO-a-1\n", "")})
    with pytest.raises(jj.FoldersOpen) as caught:
        jj.rework(tmp_path, folder, "main", "zone/a", **opts(tmp_path, fake, lock=fake_lock(events)))
    assert caught.value.folders == ("WO-a-1",)
    assert all(token in str(caught.value) for token in ("zone/a", "WO-a-1"))
    assert events == steps(folder, zit(tmp_path, "zone%2Fa"), ("--version",), "enter", place, work, open_folders, "exit")
    assert record.read_text() == "nxrrlxty\n"


@pytest.mark.parametrize("record", [pytest.param(None, id="missing"), pytest.param("", id="empty")])
def test_rework_without_record_refuses(jj, tmp_path, record):
    (tmp_path / ".jj").mkdir()
    if record is not None:
        (tmp_path / ".jj" / "codeteam-squash-zone-a").write_text(record)
    folder = tmp_path / "zone"
    events = []
    with pytest.raises(jj.JjError) as caught:
        jj.rework(tmp_path, folder, "main", "zone-a", **opts(tmp_path, FakeRunner(events=events), lock=fake_lock(events)))
    assert all(token in str(caught.value) for token in ("zone-a", "no squash to rework"))
    assert events == steps(folder, zit(tmp_path, "zone-a"), ("--version",), "enter", "exit")


@pytest.mark.parametrize("fail", [False, True], ids=["conflicted-squash-on-other-parent", "describe-fails"])
def test_rework_message_describes(jj, tmp_path, fail):
    (tmp_path / ".jj").mkdir()
    record = tmp_path / ".jj" / "codeteam-squash-zone-a"
    record.write_text("nxrrlxty\n")
    os.utime(record, ns=(1_000_000_000, 1_000_000_000))
    commit_record = tmp_path / ".jj" / "codeteam-commit-zone-a"
    commit_record.write_text("nxrrlxty c0ffee\n")
    folder = tmp_path / "zone"
    events = []
    message = "land wo-x" if fail else "-x relabel"
    place, work, open_folders = rework_reads("zone-a")
    describe = ("describe", "nxrrlxty", f"--message={message}")
    fake = FakeRunner(events=events, fail_command=list(describe) if fail else None, responses={
        place: (0, "c0ffee current\n", ""), log("@-", CHANGES): (0, "nxrrlxty\n" if fail else "other\n", ""),
        log("nxrrlxty", DETAILS): (0, "nxrrlxty 3c3883ea conflicted\n", ""),
    })
    call = lambda: jj.rework(tmp_path, folder, "main", "zone-a",  # noqa: E731
                             **opts(tmp_path, fake, lock=fake_lock(events), message=message))
    calls = [("--version",), "enter", place, work, open_folders, ("bookmark", "set", "zone-a", "-r", "nxrrlxty"),
             log("@-", CHANGES)]
    if fail:
        with pytest.raises(jj.JjError, match="operation failed"):
            call()
        calls += [describe]
    else:
        assert call() == jj.Squash("nxrrlxty", "3c3883ea", True)
        calls += [("new", "nxrrlxty"), describe, log("nxrrlxty", DETAILS)]
    assert events == steps(folder, zit(tmp_path, "zone-a"), *calls, "exit")
    assert record.read_text() == "nxrrlxty\n"
    assert record.stat().st_mtime_ns == 1_000_000_000
    if not fail:
        assert commit_record.read_text() == "nxrrlxty 3c3883ea\n"


LAND_NEW = ("new", "integration", "squash", "--no-edit", "-m", "land b")
LAND_STATUS = log("vzmymmuw", STATUS)
LAND_LIST = ("resolve", "--list", "-r", "vzmymmuw")
LAND_UNION = ("resolve", "-r", "vzmymmuw", "--tool", "union", "DECISIONS.md")


@pytest.mark.parametrize("listing,landing,match", [
    pytest.param("DECISIONS.md\n", None, None, id="unreadable-conflict"),
    pytest.param("DECISIONS.md    2-sided conflict including 1 deletion\n", (False, None, ("DECISIONS.md",), ()), None,
                 id="deletion-left-conflicted"),
    pytest.param("DECISIONS.md    2-sided conflict\n", None, "operation failed", id="union-resolve-fails"),
])
def test_land_abandons_merge_it_cannot_land(jj, tmp_path, listing, landing, match):
    folder = tmp_path / "integration"
    union = match is not None
    fake = FakeRunner(fail_command=list(LAND_UNION) if union else None, responses={
        LAND_NEW: (0, "", "Created new commit vzmymmuw a08b4c79 (conflict) (empty) land b\n"),
        LAND_STATUS: (0, "conflicted\n", ""), LAND_LIST: (0, listing, ""),
        ("check-attr", "-z", "merge", "--", "DECISIONS.md"): (0, "DECISIONS.md\0merge\0union\0", ""),
    })
    call = lambda: jj.land(tmp_path, folder, "integration", "squash", "land b", **opts(tmp_path, fake))  # noqa: E731
    if landing:
        assert call() == jj.Landing(*landing)
    else:
        with pytest.raises(jj.JjError, match=match):
            call()
    union_calls = [git_event(tmp_path, "check-attr", "-z", "merge", "--", "DECISIONS.md"), LAND_UNION] if union else []
    assert fake.events == steps(folder, None, ("--version",), LAND_NEW, LAND_STATUS, LAND_LIST, *union_calls,
                                ("abandon", "vzmymmuw"))


@pytest.mark.parametrize("history,zone,filename,record,expected", [
    pytest.param("jj", "zone/a", "codeteam-squash-zone%2Fa", "  nxrrlxty\n", "nxrrlxty", id="stripped-quoted-zone"),
    pytest.param("jj", "zone-a", "codeteam-squash-zone-a", None, None, id="missing"),
    pytest.param("jj", "zone-a", "codeteam-squash-zone-a", " \n\t", None, id="blank"),
    pytest.param("mr", "zone-a", "codeteam-squash-zone-a", "mortarid\n", "mortarid", id="mr"),
])
def test_squash_recorded(jj, tmp_path, monkeypatch, history, zone, filename, record, expected):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".git").mkdir()
    if record is not None:
        (tmp_path / (".git" if history == "mr" else ".jj") / filename).write_text(record)
    fake = FakeRunner()
    monkeypatch.setattr(subprocess, "run", fake)
    assert jj.squash_recorded(tmp_path, zone) == expected
    assert fake.events == []


def test_squash_out_names_a_squash_behind_origin_without_writes(jj, tmp_path):
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".jj" / "codeteam-squash-zone%2Fa").write_text("nxrrlxty\n")
    folder = tmp_path / "zone"
    fake = FakeRunner(responses={place_read("nxrrlxty", "main"): (0, f"{'a' * 40} behind\n", "")})
    assert jj.squash_out(tmp_path, folder, "main", "zone/a", **opts(tmp_path, fake)) == "nxrrlxty"
    assert fake.events == steps(folder, None, ("--version",), place_read("nxrrlxty", "main"))


def test_publish_refused_when_base_moved_during_move(jj, tmp_path):
    target, base = log("integration", COMMITS), log("main", COMMITS)
    move = ("bookmark", "move", "main", "--from", "d5a68e22", "--to", "1c68311e")
    fake = FakeRunner(responses={target: (0, "1c68311e\n", ""), base: [(0, "d5a68e22\n", ""), (0, "other\n", "")],
                                 move: (0, "", "No bookmarks to update.\n")})
    with pytest.raises(jj.PublishRefused) as caught:
        jj.publish(tmp_path, "main", "integration", "d5a68e22", **opts(tmp_path, fake))
    assert isinstance(caught.value, jj.JjError)
    assert (caught.value.base, caught.value.expected, caught.value.position) == ("main", "d5a68e22", "other")
    assert "nothing moved" in str(caught.value)
    assert fake.events == steps(tmp_path, None, ("--version",), target, base, move, base)
    assert all("push" not in event[1] for event in fake.events)


MOVED_ROW = 'commit_id ++ " " ++ change_id ++ " " ++ ' + STATUS
MARKERS = 'root-glob:"**/.jjconflict-*" | root-glob:"**/.jjconflict-*/**"'
COMMIT_CHANGE = 'commit_id ++ " " ++ change_id ++ "\\n"'
# _move_zone reads origin's commit once per zone (PIN) and moves that zone onto that commit.
ORIGIN = "5eed0a1c5eed"
PIN = log("main", COMMITS)


def move_reads(zone):
    # The calls of a clean move after PIN (and a squash's place read): the blocking read, the refusal's set read, the
    # three reads kept for a restore, the rebase, the settle and the forward check.
    work = f"{ORIGIN}..({zone} | @)"
    return (log(f"roots({work}):: & working_copies() ~ @", COMMITS),
            log(f"roots({work})::", MOVED_ROW),
            log(zone, COMMITS), log("@", COMMITS), log(f"roots({work})::", COMMIT_CHANGE),
            ("rebase", "-s", f"roots({work})", "-o", ORIGIN),
            ("log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, change_id ++ "\\n")'),
            log(f"{ORIGIN}..{zone}", COMMITS))


@pytest.mark.parametrize("case", ["no-record", "published", "pending", "unchanged"])
def test_move_zones_squash_states(jj, tmp_path, case):
    (tmp_path / ".jj").mkdir()
    if case != "no-record":
        (tmp_path / ".jj" / "codeteam-squash-zone%2Fa").write_text("zvkzwmto\n")
    folder = tmp_path / "zone"
    events = []
    read_squash = log(f"present(zvkzwmto) ~ ::{ORIGIN}", 'commit_id ++ " " ++ ' + STATUS)
    fake = FakeRunner(events=events, responses={
        PIN: (0, f"{ORIGIN}\n", ""),
        log(f"{ORIGIN}..zone/a", COMMITS): (0, "" if case == "no-record" else "63066422\n", ""),
        read_squash: (0, "" if case == "published" else "63066422 clean\n", ""),
        place_read("zvkzwmto", ORIGIN): (0, "c0ffee published\n" if case == "published" else "c0ffee behind\n", ""),
    })
    approved = {"zone/a": "f61cd845"} if case == "unchanged" else {}
    result = jj.move_zones(tmp_path, "main", {"zone/a": folder}, **opts(tmp_path, fake, approved=approved,
                                                                         try_lock=fake_lock(events)))
    state = {"pending": "pending", "unchanged": "unchanged"}.get(case)
    assert result == {"zone/a": jj.ZoneMove("moved", {}, state, "63066422" if state else None, None)}
    if state:
        commit_record = tmp_path / ".jj" / "codeteam-commit-zone%2Fa"
        assert commit_record.exists() and commit_record.read_text() == "zvkzwmto 63066422\n"
    calls = [PIN, *([place_read("zvkzwmto", ORIGIN)] if case != "no-record" else []), *move_reads("zone/a"),
             ("bookmark", "move", "zone/a", "--to", ORIGIN) if case == "no-record" else read_squash,
             *([("interdiff", "--from", "f61cd845", "--to", "zvkzwmto")] if case == "unchanged" else [])]
    assert events == [jj_event(tmp_path, "--version"), *steps(folder, zit(tmp_path, "zone%2Fa"), "enter", *calls, "exit")]


@pytest.mark.parametrize("closed_options", [
    pytest.param({}, id="omitted"),
    pytest.param({"closed": {"zone/x": {"ws"}}}, id="other-zone"),
    pytest.param({"closed": {"zone/b": None}}, id="none-value"),
])
def test_move_zones_later_requests_failure_continues(jj, tmp_path, closed_options):
    (tmp_path / ".jj").mkdir()
    events = []
    folders = {f"zone/{name}": tmp_path / name for name in "abcd"}
    reads = {zone: move_reads(zone) for zone in folders}
    fake = FakeRunner(events=events, fail_command=list(reads["zone/c"][5]),
                      responses={PIN: (0, f"{ORIGIN}\n", ""), reads["zone/b"][0]: (0, "5b9ac35cdb51\n", "")})
    result = jj.move_zones(tmp_path, "main", folders, **opts(tmp_path, fake, try_lock=fake_lock(
        events, {"codeteam-zit-zone%2Fa.lock"})), **closed_options)
    assert list(result) == ["zone/a", "zone/b", "zone/c", "zone/d"]
    assert result == {"zone/a": jj.ZoneMove("later", {}, None, None, None), "zone/b": jj.ZoneMove("requests", {}, None, None, None),
                      "zone/c": jj.ZoneMove("failed", {}, None, None, "jj rebase -s exited 7: operation failed"),
                      "zone/d": jj.ZoneMove("moved", {}, None, None, None)}

    def zone_steps(zone, *calls):
        return steps(folders[zone], zit(tmp_path, zone.replace("/", "%2F")), "enter", *calls, "exit")
    assert events == [jj_event(tmp_path, "--version"), *zone_steps("zone/a"),
                      *zone_steps("zone/b", PIN, reads["zone/b"][0]), *zone_steps("zone/c", PIN, *reads["zone/c"][:6]),
                      *zone_steps("zone/d", PIN, *reads["zone/d"], ("bookmark", "move", "zone/d", "--to", ORIGIN))]


def test_move_zones_union_resolved_and_non_union_left_conflicted(jj, tmp_path):
    # The zone's commits are clean as they are, so they are tried on origin as copies: the union path resolves there,
    # what is left refuses the move keyed by the zone's own commits, and the copies are abandoned with no rebase run.
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "b"
    events = []
    roots, moved = move_reads("zone/b")[:2]
    originals = ("aaaa1111aaaa1111", "bbbb2222bbbb2222")
    copies = "zvkzwmto | kzwprvzr"
    duplicate = ("duplicate", "-r", f"roots({ORIGIN}..(zone/b | @))::", "-o", ORIGIN,
                 "--config", 'templates.commit_summary="change_id ++ \\" \\" ++ commit_id"')
    conflicted = ("log", "--no-graph", "--reversed", "-r", copies, "-T", 'if(conflict, change_id ++ "\\n")')
    remaining = ("log", "--no-graph", "--reversed", "-r", copies, "-T", 'if(conflict, commit_id ++ "\\n")')
    attributes = ("check-attr", "-z", "merge", "--", "DECISIONS.md", "shared.txt")

    def markers(commit):
        return jj_event(tmp_path, "--ignore-working-copy", "file", "list", "-r", commit, MARKERS)
    fake = FakeRunner(events=events, responses={
        PIN: (0, f"{ORIGIN}\n", ""),
        moved: (0, f"{originals[1]} rlpmtnvo clean\n{originals[0]} qkxxzzon clean\n", ""),
        duplicate: (0, "", "Duplicated aaaa1111aaaa as zvkzwmto 0c0c0c0c\nDuplicated bbbb2222bbbb as kzwprvzr 0d0d0d0d\n"),
        conflicted: (0, "zvkzwmto\nkzwprvzr\n", ""),
        log("zvkzwmto", STATUS): (0, "conflicted\n", ""), log("kzwprvzr", STATUS): (0, "clean\n", ""),
        ("resolve", "--list", "-r", "zvkzwmto"): (0, "DECISIONS.md    2-sided conflict\nshared.txt    2-sided conflict\n", ""),
        attributes: (0, "DECISIONS.md\0merge\0union\0shared.txt\0merge\0unspecified\0", ""),
        remaining: (0, "c11dcf3b\n", ""), ("resolve", "--list", "-r", "c11dcf3b"): (0, "shared.txt    2-sided conflict\n", ""),
        log(copies, MOVED_ROW): (0, "c22d0e0f kzwprvzr clean\nc11dcf3b zvkzwmto conflicted\n", ""),
        tuple(markers("c22d0e0f")[1][3:]): (0, "docs/.jjconflict-base-0/a.md\ndocs/.jjconflict-base-0/b.md\n", ""),
    })
    assert jj.move_zones(tmp_path, "main", {"zone/b": folder}, **opts(tmp_path, fake, try_lock=fake_lock(events))) == \
        {"zone/b": jj.ZoneMove("conflicted", {"aaaa1111aaaa1111": ("shared.txt",),
                                              "bbbb2222bbbb2222": ("docs/.jjconflict-base-0",)}, None, None, None)}
    assert events == [jj_event(tmp_path, "--version"), *steps(
        folder, zit(tmp_path, "zone%2Fb"), "enter", PIN, roots, moved, markers(originals[0]), markers(originals[1]),
        duplicate, conflicted, log("zvkzwmto", STATUS),
        ("resolve", "--list", "-r", "zvkzwmto"), git_event(tmp_path, *attributes),
        ("resolve", "-r", "zvkzwmto", "--tool", "union", "DECISIONS.md"), log("kzwprvzr", STATUS), remaining,
        ("resolve", "--list", "-r", "c11dcf3b"), log(copies, MOVED_ROW), ("resolve", "--list", "-r", "c11dcf3b"),
        markers("c11dcf3b"), markers("c22d0e0f"), ("abandon", copies), "exit")]


def test_move_zones_restores_zone_when_rebase_settles_conflicted(jj, tmp_path):
    # The trial on the pinned origin is clean but the rebase still settles conflicted: the zone bookmark and working
    # copy go back to their commits, the rewritten ones are abandoned, and the move is refused keyed by the originals.
    (tmp_path / ".jj").mkdir()
    folder = tmp_path / "b"
    events = []
    work, moved = f"{ORIGIN}..(zone/b | @)", f"roots({ORIGIN}..(zone/b | @))::"
    zone_commit, at_commit = "aaaa1111aaaa1111", "bbbb2222bbbb2222"
    copies = "zvkzwmto | kzwprvzr"
    duplicate = ("duplicate", "-r", moved, "-o", ORIGIN,
                 "--config", 'templates.commit_summary="change_id ++ \\" \\" ++ commit_id"')
    copy_conflicts = ("log", "--no-graph", "--reversed", "-r", copies, "-T", 'if(conflict, change_id ++ "\\n")')
    conflicted = ("log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, change_id ++ "\\n")')
    remaining = ("log", "--no-graph", "--reversed", "-r", work, "-T", 'if(conflict, commit_id ++ "\\n")')
    attributes = ("check-attr", "-z", "merge", "--", "src/a.py")

    def markers(commit):
        return jj_event(tmp_path, "--ignore-working-copy", "file", "list", "-r", commit, MARKERS)
    fake = FakeRunner(events=events, responses={
        PIN: (0, f"{ORIGIN}\n", ""),
        log(moved, MOVED_ROW): (0, f"{at_commit} rlpmtnvo clean\n{zone_commit} qkxxzzon clean\n", ""),
        duplicate: (0, "", "Duplicated aaaa1111aaaa as zvkzwmto 0c0c0c0c\nDuplicated bbbb2222bbbb as kzwprvzr 0d0d0d0d\n"),
        log(copies, MOVED_ROW): (0, "0d0d0d0d kzwprvzr clean\n0c0c0c0c zvkzwmto clean\n", ""),
        log("zone/b", COMMITS): (0, f"{zone_commit}\n", ""), log("@", COMMITS): (0, f"{at_commit}\n", ""),
        log(moved, COMMIT_CHANGE): [(0, f"{at_commit} rlpmtnvo\n{zone_commit} qkxxzzon\n", ""),
                                    (0, "eeee2222 rlpmtnvo\ndddd1111 qkxxzzon\n", "")],
        conflicted: (0, "qkxxzzon\n", ""), log("qkxxzzon", STATUS): (0, "conflicted\n", ""),
        ("resolve", "--list", "-r", "qkxxzzon"): (0, "src/a.py    2-sided conflict\n", ""),
        attributes: (0, "src/a.py\0merge\0unspecified\0", ""),
        remaining: (0, "dddd1111\n", ""), ("resolve", "--list", "-r", "dddd1111"): (0, "src/a.py    2-sided conflict\n", ""),
    })
    assert jj.move_zones(tmp_path, "main", {"zone/b": folder}, **opts(tmp_path, fake, try_lock=fake_lock(events))) == \
        {"zone/b": jj.ZoneMove("conflicted", {zone_commit: ("src/a.py",)}, None, None, None)}
    assert events == [jj_event(tmp_path, "--version"), *steps(
        folder, zit(tmp_path, "zone%2Fb"), "enter", PIN, log(f"{moved} & working_copies() ~ @", COMMITS),
        log(moved, MOVED_ROW), markers(zone_commit), markers(at_commit), duplicate, copy_conflicts,
        log(copies, MOVED_ROW), markers("0c0c0c0c"), markers("0d0d0d0d"), ("abandon", copies),
        log("zone/b", COMMITS), log("@", COMMITS), log(moved, COMMIT_CHANGE),
        ("rebase", "-s", f"roots({work})", "-o", ORIGIN), conflicted, log("qkxxzzon", STATUS),
        ("resolve", "--list", "-r", "qkxxzzon"), git_event(tmp_path, *attributes), remaining,
        ("resolve", "--list", "-r", "dddd1111"), log(moved, COMMIT_CHANGE),
        ("bookmark", "set", "zone/b", "-r", zone_commit, "--allow-backwards"), ("edit", at_commit),
        ("abandon", "eeee2222 | dddd1111"), "exit")]
