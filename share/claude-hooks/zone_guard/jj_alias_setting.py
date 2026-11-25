import tomllib

from zone_guard.jj_alias_judge import jj_alias_judge


def _key_parts(key):
    """The parts of the TOML dotted key `key` as jj reads it (`"aliases".zz` and `aliases . zz` are aliases.zz), each
    lower-cased so the match is case-blind; ["aliases"] when it cannot be parsed but names aliases (judged by its
    value's text then), else []."""
    try:
        table = tomllib.loads(f"{key} = 0")
    except tomllib.TOMLDecodeError:
        return ["aliases"] if "aliases" in key.lower() else []
    parts = []
    while isinstance(table, dict) and len(table) == 1:
        name, table = next(iter(table.items()))
        parts.append(name.lower())
    return parts


def jj_alias_setting(key, value, value_options):
    """The refusal text, starting with the key, for setting the jj config `key` to the TOML text `value` (`jj config
    set`, `jj --config KEY=VALUE`; value_options: jj's global options that take a value) when it defines an alias
    jj_alias_judge refuses, or sets ui.default-command (what a bare `jj` runs) to such a command; None for other keys
    and other aliases. A key holding `$` or a backtick, or such a value holding one, is refused: the shell expands
    it to one the guard cannot see. Setting the whole `aliases` table judges each alias in it, and so does
    `aliases.NAME.definition`; a value that is not TOML, or a deeper key, is judged by its text. The key is read as
    TOML reads a dotted key (`"aliases".zz`, `aliases . zz`)."""
    parts = _key_parts(key)
    runs = parts[:1] == ["aliases"] or parts == ["ui", "default-command"]
    if any(c in key for c in "$`") or (runs and any(c in value for c in "$`")):
        return (f"{key}: its key or value holds `$` or a backtick, which the shell expands before jj reads it, so "
                "the guard cannot read what it sets; write it out")
    if not runs:
        return None
    try:
        alias = tomllib.loads(f"x = {value}")["x"]
    except tomllib.TOMLDecodeError:
        return jj_alias_judge(key, value, value_options)
    if parts[2:] == ["definition"]:   # aliases.NAME.definition: the list itself
        return jj_alias_judge(key, {"definition": alias}, value_options)
    if len(parts) > 2:   # a deeper key the guard does not model
        return jj_alias_judge(key, str(alias), value_options)
    if len(parts) == 2:
        return jj_alias_judge(key, alias, value_options)
    if not isinstance(alias, dict):   # not a table of aliases: judged by its text alone
        return jj_alias_judge(key, str(alias), value_options)
    return next((r for name, entry in alias.items()
                 if (r := jj_alias_judge(f"aliases.{name}", entry, value_options))), None)
