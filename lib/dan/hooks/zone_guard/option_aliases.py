# The config keys whose value says what an alias runs or which config is read (Orc ruling (f), #14847/#14848):
# include.* and includeIf.* pull in a file; the ruling names remote.* as well. Lower-cased, as git reads them.
ALIAS_KEYS = ("alias.", "include.", "includeif.", "remote.")


def option_aliases(given, envs):
    """The aliases git's global option words `given` set, and the config options among them the guard cannot read.

    The aliases come as {NAME lower-cased: VALUE}, a later option winning as in git: each `-c alias.NAME=VALUE`, and
    each `--config-env alias.NAME=VAR` or `--config-env=alias.NAME=VAR` as alias.NAME=<VAR's value in `envs`> (git
    splits the option's value at its last `=`). `envs` is the command's own VAR=value prefix. The options not read
    come back as `--config-env=KEY=VAR`, for a KEY in ALIAS_KEYS whose VAR `envs` does not assign (git takes it from
    the session's environment, which the guard cannot see) or assigns a value holding `$` or a backtick."""
    aliases, unknown = {}, []
    for k, word in enumerate(given):
        if word in ("-c", "--config-env") and k + 1 < len(given):
            spec = given[k + 1]
        elif word.startswith("--config-env="):
            word, spec = "--config-env", word.removeprefix("--config-env=")
        else:
            continue
        if word == "-c":
            key, _, value = spec.partition("=")
        else:
            key, _, var = spec.rpartition("=")
            value = envs.get(var)
            if value is None or "$" in value or "`" in value:
                if key.lower().startswith(ALIAS_KEYS):
                    unknown.append(f"--config-env={spec}")
                continue
        if key.lower().startswith("alias."):
            aliases[key[6:].lower()] = value
    return aliases, unknown
