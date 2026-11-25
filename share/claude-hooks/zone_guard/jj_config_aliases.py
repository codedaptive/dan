import os
import tomllib

from zone_guard.jj_alias_judge import jj_alias_judge
from zone_guard.jj_alias_setting import jj_alias_setting
from zone_guard.zone_bookmark_words import zone_bookmark_words

# jj 0.47.1's built-in commands and their clap aliases (`jj help`), which no config alias can replace. Its default
# aliases b, ci, desc and st are config, which --config and --config-file can redefine, so they are not here.
_BUILTINS = frozenset({
    "abandon", "absorb", "arrange", "bisect", "bookmark", "commit", "config", "converge", "describe", "diff",
    "diffedit", "duplicate", "edit", "evolog", "evolution-log", "file", "fix", "gerrit", "git", "help", "interdiff",
    "log", "metaedit", "new", "next", "operation", "op", "parallelize", "prev", "rebase", "redo", "resolve", "restore",
    "revert", "root", "run", "show", "sign", "simplify-parents", "sparse", "split", "squash", "status", "tag", "undo",
    "unsign", "util", "version", "workspace"})


def _values(args, option):
    """The values of jj's global `option` in args (`--config X` or `--config=X`), up to `--`."""
    out, i = [], 0
    while i < len(args) and args[i] != "--":
        name, eq, val = args[i].partition("=")
        if name == option:
            if not eq and i + 1 < len(args):
                val, i = args[i + 1], i + 1
            out.append(val)
        i += 1
    return out


def _alias_tables(data):
    """The `aliases` tables of a parsed jj config file: its own and each `[[--scope]]` entry's, nested ones too."""
    own = [data["aliases"]] if isinstance(data.get("aliases"), dict) else []
    scopes = data.get("--scope") if isinstance(data.get("--scope"), list) else []
    return own + [t for s in scopes if isinstance(s, dict) for t in _alias_tables(s)]


def _file_refusal(path, cwd, value_options):
    """The refusal for one --config-file: one the guard cannot read (a `$` or backtick in its path, no folder for a
    relative one, missing, or not TOML), or one defining an alias, or a ui.default-command, jj_alias_judge refuses."""
    unreadable = f"jj --config-file {path}: the guard cannot read it, so it cannot tell which aliases it defines"
    if any(c in path for c in "$`") or (cwd is None and not os.path.isabs(os.path.expanduser(path))):
        return unreadable
    try:
        with open(os.path.join(cwd or "", os.path.expanduser(path)), "rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return unreadable
    ui = data.get("ui") if isinstance(data.get("ui"), dict) else {}
    entries = [(f"aliases.{name}", entry) for table in _alias_tables(data) for name, entry in table.items()]
    entries += [("ui.default-command", ui["default-command"])] if "default-command" in ui else []
    return next((f"jj --config-file {path}: " + r for key, entry in entries
                 if (r := jj_alias_judge(key, entry, value_options))), None)


def jj_config_aliases(args, cwd, value_options):
    """The refusal text for a jj command (args after `jj`, run from `cwd`; value_options: jj's global options that
    take a value) whose command word is no jj built-in (_BUILTINS), so an alias may run it, when its own --config or
    --config-file defines the alias: a `--config KEY=VALUE` holding `$` or a backtick is refused, any other is judged
    as `jj config set` of it is (jj_alias_setting), and a --config-file's aliases tables and ui.default-command the
    same way (_file_refusal). None for a built-in command word, or when nothing on the command defines an alias the
    guard refuses. Not seen: JJ_CONFIG and jj's own config files."""
    words = zone_bookmark_words(args, value_options)
    if words[:1] and words[0] in _BUILTINS:
        return None
    for setting in _values(args, "--config"):
        if any(c in setting for c in "$`"):
            return (f"jj --config {setting}: it holds `$` or a backtick, which the shell expands before jj reads it, "
                    "so the guard cannot read whether it defines the alias this command runs; write it out")
        key, _, value = setting.partition("=")
        refusal = jj_alias_setting(key.strip(), value, value_options)
        if refusal:
            return "jj --config " + refusal
    return next((r for path in _values(args, "--config-file") if (r := _file_refusal(path, cwd, value_options))), None)
