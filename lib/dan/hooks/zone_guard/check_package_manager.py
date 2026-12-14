import os
import re
from pathlib import Path

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.inside_walls import inside_walls
from dan.hooks.zone_guard.outside_workspace_file import outside_workspace_file
from dan.hooks.zone_guard.package_words import package_words
from dan.hooks.zone_guard.resolve import resolve

# The flags that move where a manager starts looking for its project (npm --prefix, pnpm --dir and -C, yarn and bun
# --cwd). npm_config_prefix (any case) in the command's own environment does not: npm takes the local root from
# --prefix only and still walks up from the working folder, so the root found from that prefix is judged as well.
_START_FLAGS = ("--dir", "-C", "--prefix", "--cwd")
# The flags that pick workspaces (npm --workspace and -w, pnpm --filter and -F); a target written as a path names a
# folder, which must be inside the walls. A package name is left to the workspace walk above the project root.
_TARGET_FLAGS = ("--workspace", "-w", "--filter", "-F")
# What makes a folder a project root. Only these: a node_modules folder or a config file (bunfig.toml, .yarnrc.yml)
# would stop this walk inside the walls while pnpm, yarn and bun walk on to a package.json outside them.
_ROOT_MARKERS = ("package.json", "pnpm-workspace.yaml")
_GLOBAL_FLAGS = ("-g", "--global")   # bare, or with any value but false (npm reads --global=true, pnpm -g=true)
_ALLOWED_FORM = "run it from a project inside your walls, or point `--dir` (npm: `--prefix`; yarn, bun: `--cwd`) at one"
# Subcommands judged on the safe side: yarn's `global` and corepack's `enable` count when they are among the words
# that may be the subcommand (package_words' `early`: one may be an unknown flag's value).
_SAFE_SIDE = ((("yarn", "yarnpkg"), "global"), (("corepack",), "enable"))
# What a subcommand looks like. A refusal names the first candidate word of this shape, so an unknown flag's value
# (`npm --unknown /x install -g`) is not named as the subcommand; the text only, never the judgment.
_SUBCOMMAND_WORD = re.compile(r"[a-z][a-z0-9-]*")


def _value_of(ctx, value, cwd):
    return None if not cwd or "$" in value or "`" in value else resolve(ctx, value, cwd)


def _start(ctx, values, cwd):
    """The folder the manager starts from: the working folder, or the last start flag's value; None when it cannot be
    known."""
    start = ctx.ports.files.realpath(cwd) if cwd else None
    for flag, value in values:
        if flag in _START_FLAGS:
            start = _value_of(ctx, value, cwd)
    return start


def _global_flag(w):
    """-g or --global (bare or with any value but false), or single-dash short flags run together carrying g (-gD)."""
    flag, _, value = w.partition("=")
    if flag in _GLOBAL_FLAGS:
        return value.lower() != "false"
    return bool(re.fullmatch(r"-[A-Za-z]{2,}", w)) and "g" in w


def _is_global(flags, values, env):
    """A global flag, --location global, or the command's own npm_config_global (any value but "" or false) or
    npm_config_location=global."""
    return (any(map(_global_flag, flags))
            or any(flag == "--location" and value.lower() == "global" for flag, value in values)
            or env.get("npm_config_global", "").lower() not in ("", "false")
            or env.get("npm_config_location", "").lower() == "global")


def _target_path(value):
    """The folder a workspace target names, without pnpm's selector dressing (a leading `!`, then `^...` or `...`, a
    trailing `...`, surrounding braces); None for a package name (no `/`, not starting with `.`)."""
    t = value.removeprefix("!").removeprefix("^...").removeprefix("...").removesuffix("...")
    t = t.removeprefix("{").removesuffix("}")
    return t if "/" in t or t.startswith(".") else None


def _check_targets(ctx, what, values, start):
    for flag, value in values:
        if flag not in _TARGET_FLAGS:
            continue
        if "$" in value or "`" in value:
            deny(PKG_ROUTE + f"`{what}`: the workspace its `{flag}` names is unknown (`$`/backtick); name one inside "
                 "your walls")
        path = _target_path(value)
        if path is None:
            continue
        folder = resolve(ctx, path, start)
        if not inside_walls(ctx, folder):
            deny(PKG_ROUTE + f"`{what}` picks the workspace `{folder}` (`{flag}`), which is {ctx.outside}; name one "
                 "inside your walls", ask=(folder, "run"))


def _check_install_directory(ctx, what, values, cwd):
    """corepack enable writes its shims beside corepack itself unless --install-directory says where."""
    folder = next((value for flag, value in reversed(values) if flag == "--install-directory"), None)
    if folder is None:
        deny(PKG_ROUTE + f"`{what}` writes its shims beside corepack, outside any project; pass `--install-directory` "
             "with a folder inside your walls")
    path = _value_of(ctx, folder, cwd)
    if path is None or not inside_walls(ctx, path):
        shown = f"`{path}`, which is {ctx.outside}" if path else "a folder that is unknown (`$`/backtick)"
        deny(PKG_ROUTE + f"`{what}` would write its shims to {shown}; pass `--install-directory` with a folder inside "
             "your walls", ask=(path, "run") if path else None)


def _project_root(ctx, start):
    for folder in (start, *map(str, Path(start).parents)):
        if any(ctx.ports.files.exists(os.path.join(folder, m)) for m in _ROOT_MARKERS):
            return folder
    return None


def _check_root(ctx, what, start):
    """Refuses when walking up from start finds no project root, or one outside the walls or below a workspace file
    outside them."""
    root = _project_root(ctx, start)
    if root is None:
        deny(PKG_ROUTE + f"`{what}` finds no project root (no package.json or pnpm-workspace.yaml walking up from "
             f"`{start}`), so it would run with none or a global one; {_ALLOWED_FORM}")
    if not inside_walls(ctx, root):
        deny(PKG_ROUTE + f"`{what}` would resolve the project root `{root}` (nearest package.json or "
             f"pnpm-workspace.yaml walking up from `{start}`), which is {ctx.outside}; {_ALLOWED_FORM}", ask=(root, "run"))
    workspace = outside_workspace_file(ctx, root)
    if workspace:
        deny(PKG_ROUTE + f"`{what}` runs in the project `{root}`, and the workspace file `{workspace}` above it is "
             f"{ctx.outside}; {_ALLOWED_FORM}", ask=(workspace, "run"))


def check_package_manager(ctx, words, cwd, envs):
    """Refuses a package manager that is a global install; whose project root is not found, cannot be known, or is
    outside the session's walls (inside_walls: a lane's zone and allow-listed runs); that picks a workspace folder
    outside them, or a project whose folders above hold a workspace file outside them (outside_workspace_file): an
    install there would reach outside them. `corepack enable` is refused unless its --install-directory is inside them.
    envs is the VAR=value environment the command gets on its line: its own prefix (strip_prefix) over that of a
    segment that runs it (bash -c, eval, env -C, env -S, sudo); its npm_config_global and npm_config_location count,
    and the project root found from its npm_config_prefix is judged beside the start folder's: either refuses."""
    manager = os.path.basename(words[0])
    sub, values, flags, early = package_words(words)
    env = {k.lower(): v for k, v in envs.items() if not k.startswith(" ")}
    special = next((word for managers, word in _SAFE_SIDE if manager in managers and word in early), None)
    named = special or next((w for w in early if _SUBCOMMAND_WORD.fullmatch(w)), sub)
    what = " ".join(filter(None, (manager, named)))
    starts = [_start(ctx, values, cwd)]
    if "npm_config_prefix" in env:
        starts.append(_value_of(ctx, env["npm_config_prefix"], cwd))
    if None in starts:
        deny(PKG_ROUTE + f"`{what}`: the folder it would run in is unknown (no working folder, or `$`/backtick "
             f"in its folder flag or npm_config_prefix); {_ALLOWED_FORM}")
    if special == "global" or _is_global(flags, values, env):
        deny(PKG_ROUTE + f"`{what}` is a global install, outside any project; {_ALLOWED_FORM}")
    if special == "enable":
        _check_install_directory(ctx, what, values, cwd)
    _check_targets(ctx, what, values, starts[0])
    for start in starts:
        _check_root(ctx, what, start)
