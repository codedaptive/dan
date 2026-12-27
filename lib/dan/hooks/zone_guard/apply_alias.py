from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.zone_guard.config_includes import config_includes
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.git_am_args import git_am_args
from dan.hooks.zone_guard.git_apply_args import git_apply_args
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.refuse_include import refuse_include
from dan.hooks.zone_guard.sets_alias import sets_alias
from dan.hooks.zone_guard.unread_diff_refused import unread_diff_refused
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS

_PATCH_READERS = {"apply": git_apply_args, "am": git_am_args}


def _remedy(reading: bool) -> str:
    by_name = "run the git commands the alias stands for by name"
    return f"use git apply FILE or git am FILE to apply a patch, or {by_name}" if reading else by_name


def _unread_config_env(name: str, unknown: list[str], reading: bool) -> None:
    deny(f"git `{name}` with {', '.join(f'`{u}`' for u in unknown)}, "
         f"an alias the guard cannot read: {_remedy(reading)}")


def apply_alias(ctx, args: list[str], i: int, envs: dict[str, str], folder: str | None,
                *, reads_stdin: bool) -> tuple[str, list[str], str | None, str] | None:
    """The subcommand `args` resolve to (`apply` or `am`), its patch files, last -p value and --directory root; None
    when they read no patch."""
    if i >= len(args):
        return None
    aliases, unknown = option_aliases(args[:i], envs)
    includes = config_includes(args[:i], envs)
    if not reads_stdin and designer_seat(ctx):
        given = config_includes(args[:i], {})
        if given:
            refuse_include(f"git `{args[i]}`", given)
    guarded = unread_diff_refused(ctx)
    if guarded and (includes or _expansion_includes(args[i:], aliases, envs)):
        aliases = {}
    reading = reads_stdin
    staff_lookup = not reads_stdin and read_only_seat(ctx)
    quiet = not reads_stdin
    missing = None

    def lookup(name: str, extra: list[str]) -> str | None:
        nonlocal missing
        if quiet and any(sets_alias(unread.key, name) for unread in unknown):
            return None
        if reading and unknown:
            _unread_config_env(name, [unread.option for unread in unknown], reading)
        if staff_lookup or lane_session(ctx) or (quiet and folder is not None):
            return config_alias(ctx, name, folder or ctx.SWT, args, envs, extra)
        missing = name
        return None

    chain = alias_chain(args[i:], aliases, envs, lookup, unknown, includes)
    refuse_shell = guarded and (reads_stdin or not lane_session(ctx))
    result = _inspect(chain, args[i], reading, includes, unknown, refuse_shell, quiet)
    if missing is not None:
        deny(f"git `{missing}` runs an alias from git config the guard cannot read: {_remedy(reading)}")
    return result


def _expansion_includes(words, aliases, envs):
    found: list[str] = []
    for _ in alias_chain(words, aliases, envs, includes=found):
        if found:
            return True
    return False


def _check_unknown(name, unknown, reading, quiet):
    unread = [entry.option for entry in unknown if sets_alias(entry.key, name)
              and not (quiet and entry.from_environment and entry.variable == "GIT_CONFIG_COUNT")]
    if unread and (reading or quiet):
        _unread_config_env(name, unread, reading)


def _inspect(chain, subcommand, reading, includes, unknown, refuse_shell, quiet):
    for words in chain:
        if reading and includes:
            _unread_config_env(words[0], includes, reading)
        if words[0] in GIT_BUILTINS:
            reader = _PATCH_READERS.get(words[0])
            parsed = reader(words[1:]) if reader else None
            return (words[0], *parsed) if parsed else None
        _check_unknown(words[0], unknown, reading, quiet)
        if refuse_shell and words[0].startswith("!"):
            deny(f"git `{subcommand}` runs a `!` alias the guard cannot follow: {_remedy(reading)}")
    return None
