"""Select shell tests, expand owned paths and prepare the pytest child."""
import os
import re
import shlex
from collections.abc import Mapping
from pathlib import Path
from dan.paths.moves import folder_kind
from dan.testsel.kinds import KIND_OPTION, PLUGIN


# $NAME or ${NAME...}; \b keeps $GROUPS, $GROUP_ID and $CODETEAM_TEST_GROUPS out.
GROUP_EXPANSION = re.compile(r"\$\{?(?:CODETEAM_TEST_GROUP|GROUP)\b")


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
    # Resolved, not compared as text: ./ or zone/.. is the root too, and must not run as a
    # plain folder (pytest over every lane's tests).
    if canonical(root / target) != canonical(root):
        return [(target, False)]
    owns = [e for e in environ.get("CODETEAM_OWNS", "").split(":") if e]
    if not owns:
        emit(f"test-one: DIR={target} is the repo root, which means the lane's owned "
              "paths, and CODETEAM_OWNS is empty; set CODETEAM_OWNS or give DIR a folder")
        return None
    return [(m, True) for e in owns for m in sorted(matches(root, e))]


KEEP = ("CODETEAM_HOME", "CODETEAM_BUILD_JOBS", "CODETEAM_BUILDQ_TICKET", "CODETEAM_LANDING",
        "CODETEAM_TEST_GROUP", "CODETEAM_RIT_SELECTOR")
DROP = ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "DIR", "PYTEST_ADDOPTS")


def child_command(environ: Mapping[str, str], py: str, group: str, kinds: bool, *, lib, emit) -> tuple[list[str], dict[str, str]]:
    """The pytest command (`-p no:cacheprovider`: no .pytest_cache folder in the worktree) and the children's
    environment; with `kinds` (CODETEAM_KINDS_BY_NAME=1), after saying so, both as with_kinds makes them for
    `group`. A PYTEST_ADDOPTS in `environ` is left out of the environment and its words appended to the command, so
    only pytest sees it."""
    env = {k: v for k, v in environ.items()
           if k not in DROP and (k in KEEP or not k.startswith(("CODETEAM_", "HERDR_")))}
    pytest = [py, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    if kinds:
        emit(f"test-one: kinds by name (CODETEAM_KINDS_BY_NAME=1): this {group} run runs only tests named {group}; "
              "an unnamed test is a ZUT, unit run only")
        pytest, env = with_kinds(pytest, env, group, lib=lib)
    return pytest + shlex.split(environ.get("PYTEST_ADDOPTS", "")), env


# zone-tool builds its pytest command with this option last before the path; the plugin's options follow it.
AFTER = "no:cacheprovider"


def with_kinds(cmd: list[str], env: Mapping[str, str], group: str, *, lib: str) -> tuple[list[str], dict[str, str]]:
    """New copies of cmd, with the plugin options after "-p no:cacheprovider", and env, with LIB first on its
    PYTHONPATH; neither input is changed."""
    at = cmd.index(AFTER) + 1
    return ([*cmd[:at], "-p", PLUGIN, f"{KIND_OPTION}={group}", *cmd[at:]],
            {**env, "PYTHONPATH": os.pathsep.join(filter(None, [lib, env.get("PYTHONPATH")]))})
