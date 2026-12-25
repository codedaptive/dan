import os

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.first_operand import first_operand
from dan.hooks.zone_guard.manifest_landing_root import manifest_landing_root
from dan.hooks.zone_guard.manifest_table import cached_manifest
from dan.manifest.landing import jin_off_team_tree

_JIN = {"ccjin", "cjin"}
_RUNS = {"prove", "run", "tests-for"}
_HELP = {"--help", "-h"}


def _asks_help(args, verb):
    after = args[args.index(verb) + 1:]
    if verb == "run":
        return bool(after) and after[0] in _HELP
    return any(a in _HELP for a in (after[:after.index("--")] if "--" in after else after))


def _team_root(ctx, team) -> str | None:
    try:
        root = manifest_landing_root(ctx, team)
        if not isinstance(root, str):
            return None
        expanded = ctx.expanded(root)
        return str(ctx.resolved(expanded)) if expanded.is_absolute() else None
    except (OSError, ValueError, TypeError, RuntimeError):
        return None


def jin_off_refusal(ctx, words: list[str], cwd: str | None) -> None:
    if os.path.basename(words[0]) == "codeteam-slot":
        words = words[1:]
    if not words or os.path.basename(words[0]) not in _JIN:
        return
    verb = first_operand(words[1:])
    if verb not in _RUNS or _asks_help(words[1:], verb):
        return
    team = cached_manifest(ctx)
    folder = str(ctx.resolved(ctx.expanded(os.path.join(ctx.cwd, cwd or ""))))
    if jin_off_team_tree(team, folder, _team_root(ctx, team)):
        deny(f"{PKG_ROUTE}Jin is off for this team (`[land] jin = 0`): `{os.path.basename(words[0])} {verb}` "
             "does not run in its trees; run tests by file with `make zone-test-one DIR=<folder>`")
