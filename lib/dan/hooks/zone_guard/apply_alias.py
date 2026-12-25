from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.alias_chain import alias_chain
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.zone_guard.config_includes import config_includes
from dan.hooks.zone_guard.git_am_args import git_am_args
from dan.hooks.zone_guard.git_apply_args import git_apply_args
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.read_only_seat import read_only_seat
from dan.hooks.zone_guard.sets_alias import sets_alias
from dan.hooks.zone_guard.unread_diff_refused import unread_diff_refused
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS

_PATCH_READERS = {"apply": git_apply_args, "am": git_am_args}


def _unread_config_env(name: str, unknown: list[str]) -> None:
    deny(f"git `{name}` reading stdin with {', '.join(f'`{u}`' for u in unknown)}, "
         "an alias the guard cannot read: use git apply FILE or git am FILE")


def apply_alias(ctx, args: list[str], i: int, envs: dict[str, str], folder: str | None,
                *, reads_stdin: bool) -> tuple[str, list[str], str | None, str] | None:
    """The subcommand `args` resolve to (`apply` or `am`), its patch files, last -p value and --directory root; None
    when they read no patch."""
    if i >= len(args):
        return None
    aliases, unknown = option_aliases(args[:i], envs)
    includes = config_includes(args[:i], envs)
    guarded = unread_diff_refused(ctx)
    if guarded and (includes or _expansion_includes(args[i:], aliases, envs)):
        aliases = {}
    reading = guarded and reads_stdin
    staff_lookup = not reads_stdin and read_only_seat(ctx)
    quiet = guarded and not reads_stdin
    missing = None

    def lookup(name: str, extra: list[str]) -> str | None:
        nonlocal missing
        if quiet and any(sets_alias(unread.key, name) for unread in unknown):
            return None
        if reading and unknown:
            _unread_config_env(name, [unread.option for unread in unknown])
        if staff_lookup or lane_session(ctx) or (quiet and folder is not None):
            return config_alias(ctx, name, folder or ctx.SWT, args, envs, extra)
        missing = name
        return None

    resolve = lookup if reading or quiet else None
    chain = alias_chain(args[i:], aliases, envs, resolve, unknown, includes)
    refuse_shell = guarded and (reads_stdin or not lane_session(ctx))
    result = _inspect(chain, args[i], reading, includes, unknown, refuse_shell, envs if quiet else {})
    if missing is not None:
        deny(f"git `{missing}` runs an alias from git config the guard cannot read: "
             "use git apply FILE or git am FILE")
    return result


def _expansion_includes(words, aliases, envs):
    found: list[str] = []
    for _ in alias_chain(words, aliases, envs, includes=found):
        if found:
            return True
    return False


def _check_unknown(name, unknown, reading, staff_envs):
    unread = [entry for entry in unknown if sets_alias(entry.key, name)]
    if reading and unread:
        _unread_config_env(name, [entry.option for entry in unread])
    for entry in unread:
        if entry.from_environment and entry.variable == "GIT_CONFIG_COUNT":
            continue
        if entry.variable in staff_envs:
            deny(f"git `{name}` with `{entry.option}`: the guard cannot read the alias: "
                 "use git apply FILE or git am FILE")


def _inspect(chain, subcommand, reading, includes, unknown, refuse_shell, staff_envs):
    for words in chain:
        if reading and includes:
            _unread_config_env(words[0], includes)
        if words[0] in GIT_BUILTINS:
            reader = _PATCH_READERS.get(words[0])
            parsed = reader(words[1:]) if reader else None
            return (words[0], *parsed) if parsed else None
        _check_unknown(words[0], unknown, reading, staff_envs)
        if refuse_shell and words[0].startswith("!"):
            deny(f"git `{subcommand}` runs a `!` alias the guard cannot follow: "
                 "use git apply FILE or git am FILE")
    return None
