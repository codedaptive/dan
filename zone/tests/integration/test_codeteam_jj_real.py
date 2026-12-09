"""codeteam_jj's locks and the real jj/Git sandbox helpers other integration files load.

The sandbox's repositories, remotes, workspaces, JJ_CONFIG file and the XDG_CONFIG_HOME folder jj keeps per-repo config
in are request-owned children of the team's sandbox. They start as a copy of one session seed (conftest.py's
jj_real_seed), which runs only git, sits in pytest's temp folder and is copied into each sandbox, origin then pointed at
the copy's bare remote. Other files load `sandbox`, `zone_only`, `_record`, `_advance_local_base`, Sandbox, jj_folders
and JJ from here, and conftest.py loads `_isolate`. The real HOME stays visible so a leak into ~/.config/jj shows rather
than hiding behind a fake home; the check compares ~/.config/jj/config.toml and the repos entries naming the sandbox,
not the whole folder, since other teams' jj writes its own registry entries there while a test runs. These are
integration tests: they take real locks and run real jj, so they run in the integration group.
"""

from contextlib import contextmanager, nullcontext
import fcntl
import importlib.util
import os
from pathlib import Path
import subprocess

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

_SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_real_sandbox", Path(__file__).resolve().parent / "test_codeteam_jj_real_sandbox.py",
)
_helper = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_helper)
# Other files reach Sandbox, jj_folders and JJ as _real.<name>, and conftest.py reaches _isolate.
Sandbox = _helper.Sandbox
_isolate = _helper._isolate
_user_config_kept = _helper._user_config_kept
jj_folders = _helper.jj_folders
JJ = _helper.JJ

_TEMPLATE_SPEC = importlib.util.spec_from_file_location(
    "codeteam_jj_real_template_for_jj_real",
    Path(__file__).resolve().parent / "test_codeteam_jj_real_template.py",
)
_tpl = importlib.util.module_from_spec(_TEMPLATE_SPEC)
_TEMPLATE_SPEC.loader.exec_module(_tpl)


@pytest.fixture
def sandbox(monkeypatch, jj_real_seed):
    """One sandbox per row, copied from the session's seed, its env undone when the row ends."""
    with _helper._built_sandbox(monkeypatch, jj_real_seed) as box:
        yield box


def _record(box, folder, bookmark, message):
    box.jj("describe", "-m", message, cwd=folder)
    box.jj("bookmark", "set", bookmark, "-r", "@", cwd=folder)
    return box.commit_id(bookmark, cwd=folder)


@contextmanager
def _nonblocking_exclusive(path):
    # Default acquisition waits (§5.1). A real LOCK_NB probe through the public
    # lock hook proves exclusion without a sleep, a wait or a timing assertion: it fails at once when held.
    with path.open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _build_zone_only(box):
    box.initialize()
    zone = box.root / "zone-folder"
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone-test", ["zone", "docs"], config=box.config,
    )
    return zone


@pytest.fixture
def zone_only(sandbox):
    return sandbox, _build_zone_only(sandbox)


def _advance_local_base(box, path="other/hidden.txt", text="published work\n"):
    """Create an independently published local base; the bare remote stays put."""
    expected = box.commit_id("main")
    box.jj("new", "main")
    (box.repo / path).write_text(text)
    tip = _record(box, box.repo, "integration", "independent published work")
    assert jj_folders.publish(
        box.repo, "main", "integration", expected, config=box.config,
    ) == tip
    return tip


def test_try_exclusive_joins_real_flock_contention_and_release_even_after_exception(tmp_path):
    path = tmp_path / "exclusive.lock"
    with _nonblocking_exclusive(path):
        with jj_folders._try_exclusive(path) as held:
            assert held is False
        # A failed probe must not release another open file's lock.
        with pytest.raises(BlockingIOError):
            with _nonblocking_exclusive(path):
                pytest.fail("the original lock was released")
    with jj_folders._try_exclusive(path) as held:
        assert held is True
        with pytest.raises(BlockingIOError):
            with _nonblocking_exclusive(path):
                pytest.fail("the acquired lock did not exclude another holder")
    with _nonblocking_exclusive(path):
        pass
    with pytest.raises(RuntimeError, match="leave locked context"):
        with jj_folders._try_exclusive(path) as held:
            assert held is True
            raise RuntimeError("leave locked context")
    with _nonblocking_exclusive(path):
        pass


@pytest.mark.parametrize(
    ("repo_location", "raises"),
    [("outside-repo", False), ("sandbox-repo", True)],
    ids=["outside-repo", "sandbox-repo"],
)
def test_user_config_kept(tmp_path, repo_location, raises):
    user_config = tmp_path / "config-home" / "jj"
    user_config.mkdir(parents=True)
    (user_config / "config.toml").write_text("")
    jj_config = tmp_path / "jj.toml"
    jj_config.write_text('[user]\nname = "Test"\nemail = "test@example.invalid"\n')
    sandbox_root = (tmp_path / "sandbox").resolve()
    sandbox_root.mkdir()
    repo = sandbox_root / "repo" if repo_location == "sandbox-repo" else tmp_path / "other-repo"
    env = {key: value for key, value in os.environ.items() if not key.startswith(("JJ_", "GIT_"))}
    env.update(XDG_CONFIG_HOME=str(user_config.parent), JJ_CONFIG=str(jj_config))
    completed = False

    with pytest.raises(AssertionError) if raises else nullcontext():
        with _user_config_kept(user_config, sandbox_root):
            for args in ([JJ, "git", "init", str(repo)],
                         [JJ, "--repository", str(repo), "config", "set", "--repo", "user.name", "Test"]):
                result = subprocess.run(
                    args, cwd=tmp_path, env=env, capture_output=True, text=True,
                    stdin=subprocess.DEVNULL,
                )
                assert result.returncode == 0, (args, result.stdout, result.stderr)
            metadata = list((user_config / "repos").glob("*/metadata.binpb"))
            assert len(metadata) == 1
            assert os.fsencode(repo.resolve()) in metadata[0].read_bytes()
            completed = True
    assert completed
