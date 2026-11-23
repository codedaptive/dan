import tomllib

# jj's own command names, which an alias of the same name cannot replace.
_BOOKMARK = ("bookmark", "b")


def _strip(args, value_options, configs):
    """args without jj's global options that take a value (and their values: --opt value, --opt=value, -R<path>),
    each --config value appended to configs. Words from `--` on are kept as they are."""
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return out + args[i:]
        opt, eq, value = a.partition("=")
        if a in value_options:
            if a == "--config" and i + 1 < len(args):
                configs.append(args[i + 1])
            i += 2
            continue
        if eq and opt in value_options:
            if opt == "--config":
                configs.append(value)
        elif not (a.startswith("-R") and len(a) > 2):
            out.append(a)
        i += 1
    return out


def _read_aliases(text, aliases):
    """Adds the aliases one `--config NAME=VALUE` defines to `aliases`. False when an aliases key cannot be read as
    TOML and names bookmark: the guard cannot tell what it runs."""
    key, _, value = text.partition("=")
    if not key.strip().startswith("aliases"):
        return True
    try:
        table = tomllib.loads(f"{key} = {value}").get("aliases")
    except tomllib.TOMLDecodeError:
        return "bookmark" not in text
    if isinstance(table, dict):
        aliases.update({k: v for k, v in table.items() if isinstance(v, list) and all(isinstance(w, str) for w in v)})
    return True


def zone_bookmark_words(args, value_options):
    """jj's words from the command word on, with the global options that take a value removed and a command word
    that a command-line `--config aliases.NAME=[...]` defines replaced by its words (again while the result is
    another such alias; each alias once, as jj refuses a recursive one). None when an aliases key that names
    bookmark cannot be read. Aliases from jj's config files are not read."""
    configs = []
    words = _strip(args, value_options, configs)
    aliases = {}
    if not all(_read_aliases(text, aliases) for text in configs):
        return None
    while True:
        i = next((n for n, w in enumerate(words) if not w.startswith("-")), len(words))
        if i == len(words) or words[i] in _BOOKMARK or words[i] not in aliases:
            return words[i:]
        words = words[:i] + _strip(aliases.pop(words[i]), value_options, []) + words[i + 1:]
