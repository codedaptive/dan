import re
from pathlib import Path

from dan.hooks.harness_guard.discovered_git_dir import discovered_git_dir
from dan.hooks.session import Session
from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.in_lane_scratch import in_lane_scratch
from dan.hooks.zone_guard.read_config import read_config
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites

_HOOKS = ("pre-commit", "pre-merge-commit", "prepare-commit-msg", "commit-msg", "post-commit",
          "post-rewrite", "pre-push", "reference-transaction", "pre-auto-gc", "post-index-change")


def _common(ctx, folder, git_dir, env):
    marker = git_dir / "commondir"
    if "GIT_COMMON_DIR" in env:
        value = env["GIT_COMMON_DIR"]
        if not value or shell_rewrites(value):
            return None
        path = Path(folder) / ctx.expand(value)
    elif ctx.lexists(str(marker)):
        value = ctx.ports.files.read_text(marker).rstrip("\r\n")
        if not value:
            return None
        path = git_dir / value
    else:
        path = git_dir
    return Path(ctx.ports.files.realpath(path))


def _trees(ctx, folder, git_dir, args, envs, env):
    _, placed, _, discovered, blind = git_globals(["git", *args], env)
    if blind or any(not path or shell_rewrites(path) for path in placed + discovered):
        return False
    trees = [Path(folder) / ctx.expand(path) for path in placed]
    trees.extend(git_dir / path for path in discovered)
    config = read_config(ctx, folder, args, envs, [], ["--get", "core.worktree"])
    if config.returncode == 0:
        value = config.text().removesuffix("\n")
        if not value:
            return False
        trees.append(git_dir / value)
    elif config.returncode != 1:
        return False
    return all(in_lane_scratch(ctx, path, ("scratchpad",)) for path in trees)


def clone_dirs(ctx: Session, folder: str, args: list[str], options: list[tuple[str, str]],
               envs: dict[str, str]) -> Path | None:
    env = {**ctx.env, **envs}
    files = ctx.ports.files
    explicit = next((v for k, v in reversed(options) if k == "--git-dir"), env.get("GIT_DIR"))
    source = discovered_git_dir(ctx, folder) if explicit is None else Path(folder) / ctx.expand(explicit)
    git_dir = Path(files.realpath(source))
    if not files.is_dir(git_dir) or not in_lane_scratch(ctx, git_dir, ("scratchpad",)):
        return None
    head = files.read_bytes(git_dir / "HEAD")
    if not re.fullmatch(rb"(?:ref: refs/[^\s\0]+|[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?)\n?", head):
        return None
    common = _common(ctx, folder, git_dir, env)
    if common is None or not files.is_dir(common) or not in_lane_scratch(ctx, common, ("scratchpad",)):
        return None
    if any(files.executable(common / "hooks" / name) for name in _HOOKS):
        return None
    if not _trees(ctx, folder, git_dir, args, envs, env):
        return None
    return common
