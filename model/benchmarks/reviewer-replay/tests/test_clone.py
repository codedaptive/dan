"""rr.clone: make_clone fetches only the reviewed head, and leak_check finds any later commit.

The integration fixture is a three-commit history c1 -> c2 -> c3 on `main` with a tag on c3: c2 stands for the
reviewed head, c3 for the fix that came after it, which the clone must never contain.
"""
import os
import subprocess
from pathlib import Path

import pytest

from conftest import _integration_only
from rr.clone import leak_check, make_clone

pytestmark = _integration_only


def _env(home: Path) -> dict:
    # Isolate git from the user's and the system's config, so no hook, template or alias applies.
    env = dict(os.environ)
    env.update(
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_CONFIG_NOSYSTEM="1",
        HOME=str(home),
        GIT_TERMINAL_PROMPT="0",
    )
    return env


def git(repo: Path, *args: str, env: dict, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "user.name=rr-test", "-c", "user.email=rr-test@example.invalid",
         "-C", str(repo), *args],
        env=env, check=check, capture_output=True, text=True,
    )


def _commit(repo: Path, content: str, msg: str, env: dict) -> str:
    (repo / "file.txt").write_text(content)
    git(repo, "add", "file.txt", env=env)
    git(repo, "commit", "-q", "-m", msg, env=env)
    return git(repo, "rev-parse", "HEAD", env=env).stdout.strip()


@pytest.fixture
def fixture_repo(tmp_path):
    """c1 -> c2 -> c3 on main, tag `landed` on c3. Returns (repo, env, c1, c2, c3)."""
    home = tmp_path / "home"
    home.mkdir()
    env = _env(home)
    repo = tmp_path / "source"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main", env=env)
    c1 = _commit(repo, "one\n", "c1", env)
    c2 = _commit(repo, "two\n", "c2", env)
    c3 = _commit(repo, "three\n", "c3", env)
    git(repo, "tag", "landed", c3, env=env)
    return repo, env, c1, c2, c3


def _refs(repo: Path, env: dict) -> str:
    return git(repo, "for-each-ref", env=env).stdout


def _assert_clean_clone(dest: Path, env: dict, c2: str, c3: str, content: str) -> None:
    assert git(dest, "rev-parse", "HEAD", env=env).stdout.strip() == c2
    assert (dest / "file.txt").read_text() == content
    assert leak_check(dest, [c3]) == []
    reach = git(dest, "rev-list", "--all", "--reflog", env=env).stdout.split()
    assert c3 not in reach
    assert git(dest, "cat-file", "-e", c3, env=env, check=False).returncode != 0
    assert git(dest, "remote", env=env).stdout.strip() == ""
    assert not (dest / ".git" / "logs").exists()
    assert not (dest / ".git" / "FETCH_HEAD").exists()


def test_make_clone_holds_head_and_nothing_after(fixture_repo, tmp_path):
    repo, env, _c1, c2, c3 = fixture_repo
    before = _refs(repo, env)
    dest = tmp_path / "clone"
    make_clone(repo, c2, dest)
    _assert_clean_clone(dest, env, c2, c3, "two\n")
    assert _refs(repo, env) == before


def test_make_clone_fetches_head_unreachable_from_any_ref(fixture_repo, tmp_path):
    # Most real reviewed heads are reachable from no ref: drop the tag and reset main to c1,
    # keeping c2 and c3 as objects in the source repo.
    repo, env, c1, c2, c3 = fixture_repo
    git(repo, "tag", "-d", "landed", env=env)
    git(repo, "reset", "-q", "--hard", c1, env=env)
    assert git(repo, "branch", "--contains", c2, env=env).stdout.strip() == ""
    assert git(repo, "tag", "--contains", c2, env=env).stdout.strip() == ""
    assert git(repo, "cat-file", "-e", c2, env=env).returncode == 0
    before = _refs(repo, env)
    dest = tmp_path / "clone"
    make_clone(repo, c2, dest)
    _assert_clean_clone(dest, env, c2, c3, "two\n")
    assert _refs(repo, env) == before


def test_leak_check_flags_plain_clone(fixture_repo, tmp_path):
    repo, env, _c1, c2, c3 = fixture_repo
    plain = tmp_path / "plain"
    subprocess.run(["git", "clone", "-q", str(repo), str(plain)], env=env, check=True,
                   capture_output=True)
    git(plain, "checkout", "-q", "--detach", c2, env=env)
    assert leak_check(plain, [c3]) == [c3]
