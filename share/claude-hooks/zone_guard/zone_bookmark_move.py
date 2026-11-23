import re

from zone_guard.long_option import long_option
from zone_guard.zone_bookmark_alias import zone_bookmark_alias
from zone_guard.zone_bookmark_sub import zone_bookmark_sub
from zone_guard.zone_bookmark_words import zone_bookmark_words

# The long options of each jj 0.47.1 bookmark subcommand zone_bookmark_sub names.
_LONGS = {"set": ("--revision", "--to", "--allow-backwards", "--help"),
          "move": ("--from", "--to", "--allow-backwards", "--help"),
          "delete": ("--help",), "forget": ("--include-remotes", "--help"), "rename": ("--overwrite-existing", "--help")}
_VALUE_LONGS = ("--revision", "--to", "--from")
_VALUE_SHORTS = "rtfR"   # -r/-t/-f, and the global -R when it sits inside a short-flag group
_PATTERN = re.compile(r"[a-z][a-z-]*:", re.IGNORECASE)   # glob:, substring:, regex:, glob-i:, ...


def _dangerous(name):
    """A name that is, or may match, a zone bookmark: zone/... (case aside) after an optional exact:, or any other
    pattern: a kind: prefix, or a glob character (jj reads a bare name as a glob)."""
    exact = name.removeprefix("exact:")
    return (exact.lower().startswith("zone/") or (exact == name and _PATTERN.match(name) is not None)
            or any(c in name for c in "*?["))


def _sub_args(rest, longs):
    """(the names, whether -B/--allow-backwards is given) from a bookmark subcommand's words."""
    names, backwards, i = [], False, 0
    while i < len(rest):
        a = rest[i]
        i += 1
        if a == "--":
            return names + rest[i:], backwards
        if a.startswith("--"):
            opt = long_option(a.partition("=")[0], longs)
            backwards |= opt == "--allow-backwards"
            i += opt in _VALUE_LONGS and "=" not in a
        elif a.startswith("-") and len(a) > 1:
            for n, c in enumerate(a[1:], 2):
                backwards |= c == "B"
                if c in _VALUE_SHORTS:
                    i += n == len(a)   # the value is the next word unless it is attached
                    break
        else:
            names.append(a)
    return names, backwards


def zone_bookmark_move(args, value_options):
    """The refusal text for a jj command (args after `jj`; value_options: jj's global options that take a value)
    that can move a zone bookmark back or sideways, delete it or rename it; None for any other command.
    Refused: set or move with -B/--allow-backwards and a zone name, move with no names (--from alone moves every
    bookmark at those revisions), delete and forget with a zone name, rename from or to one. A zone name is any name
    _dangerous judges may match zone/<x>. `jj config set` of an alias that runs one of these subcommands is refused
    too (zone_bookmark_alias).
    Forward moves stay allowed: jj 0.47.1's set and move refuse a backwards or sideways move without -B, and a
    forward move only shrinks own_changes (`::@ ~ ::zone`), so it cannot widen what counts as the request's own; the
    coordinator's `jj bookmark move <zone> --to @-` (SPEC-tatertot-stage5 G4) needs it.
    Not judged: jj undo, op restore and op revert, jj git fetch and git import, rewrites that carry a bookmark along
    (rebase, abandon), and aliases in jj's config files (written by `jj config edit` or another editor, redefining a
    default alias such as st or b, or in a file JJ_CONFIG names on the command: check_jj gets no VAR= prefix).
    Not reached: an unwalled whole-repo lane, which check_command never sends to check_jj (it calls check_jj only
    when active() or walls()), so its jj bookmark moves are not refused."""
    words = zone_bookmark_words(args, value_options)
    run = zone_bookmark_sub(words)
    if run is None:
        return zone_bookmark_alias(words, value_options)
    sub, rest = run
    names, backwards = _sub_args(rest, _LONGS[sub])
    if sub == "move" and not names:
        return ("jj bookmark move with no names: --from moves every bookmark at those revisions, the zone bookmark "
                "too; name the bookmarks to move")
    if sub in ("set", "move") and not backwards:
        return None
    name = next((n for n in names if _dangerous(n)), None)
    if name is None:
        return None
    return (f"jj bookmark {sub} on `{name}`: a lane may not move its zone bookmark back, delete or rename it "
            "(the guard's generated-write check reads the request's base from it)")
