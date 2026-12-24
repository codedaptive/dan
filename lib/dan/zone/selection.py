"""Select shell tests, expand owned paths and prepare the pytest child."""
import re
import shlex
from collections.abc import Mapping
from pathlib import Path
from dan.paths.env_name import env_name
from dan.paths.env_prefix import env_prefix
from dan.paths.moves import folder_kind
from dan.testsel.kinds import KIND_OPTION


_TEST_GROUP = env_name("CODETEAM_TEST_GROUP")
_OWNS = env_name("CODETEAM_OWNS")
_STRIP = (env_prefix(), env_name("CODETEAM_"), "HERDR_")
GROUP_EXPANSION = re.compile(r"\$\{?(?:" + re.escape(_TEST_GROUP) + r"|GROUP)\b")


def shell_test_kind(path: Path, rel: str, *, files) -> str | None:
    """The folder kind of rel; else None when the script expands the group variable; else "unit"."""
    kind = folder_kind(rel)
    if kind:
        return kind
    try:
        text = files.read_text(path, errors="replace")
    except OSError:
        return "unit"
    return None if GROUP_EXPANSION.search(text) else "unit"


def shell_skip_kind(path: Path, rel: str, group: str, *, files) -> str | None:
    """The kind the script at path (rel from the repo root) belongs to when it is not group; None when it runs."""
    kind = shell_test_kind(path, rel, files=files)
    return None if kind in (None, group) else kind


def dir_paths(target: str, root: Path, environ: Mapping[str, str], *, matches, canonical, emit) -> list[tuple[str, bool]] | None:
    """(path relative to root, owned) for each path to plan; None, after saying why, for the root with
    CODETEAM_OWNS empty or unset (refused rather than passing with no tests or running the whole repo)."""
    if canonical(root / target) != canonical(root):
        return [(target, False)]
    owns = [e for e in environ.get(_OWNS, "").split(":") if e]
    if not owns:
        emit(f"test-one: DIR={target} is the repo root, which means the lane's owned "
              f"paths, and {_OWNS} is empty; set {_OWNS} or give DIR a folder")
        return None
    return [(m, True) for e in owns for m in sorted(matches(root, e))]


KEEP = tuple(env_name("CODETEAM_" + name)
             for name in ("HOME", "BUILD_JOBS", "BUILDQ_TICKET", "LANDING", "TEST_GROUP", "RIT_SELECTOR"))
DROP = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "DIR", "PYTEST_ADDOPTS")


def child_environment(environ: Mapping[str, str]) -> dict[str, str]:
    return {k: v for k, v in environ.items()
            if k not in DROP and (k in KEEP or not k.startswith(_STRIP))}


def child_command(environ: Mapping[str, str], py: str, group: str, kinds: bool, *, kind_runner, emit) -> tuple[list[str], dict[str, str]]:
    """The pytest command (`-p no:cacheprovider`: no .pytest_cache folder in the worktree) and the children's
    environment; with `kinds` (CODETEAM_KINDS_BY_NAME=1), after saying so, using the checkout’s pytest entry for
    `group`. A PYTEST_ADDOPTS in `environ` is left out of the environment and its words appended to the command, so
    only pytest sees it."""
    env = child_environment(environ)
    pytest = [py, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    if kinds:
        emit(f"test-one: kinds by name (CODETEAM_KINDS_BY_NAME=1): this {group} run runs only tests named {group}; "
              "an unnamed test is a ZUT, unit run only")
        pytest = [py, kind_runner, *pytest[3:], f"{KIND_OPTION}={group}"]
    return pytest + shlex.split(environ.get("PYTEST_ADDOPTS", "")), env
