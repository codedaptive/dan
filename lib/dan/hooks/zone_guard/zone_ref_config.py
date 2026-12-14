from dan.hooks.zone_guard.config_set import config_set


def zone_ref_config(rest):
    """The alias `git config` with the words `rest` sets, as (NAME, VALUE), else None: a key config_set reads whose
    name starts `alias.`, read case-insensitively."""
    setting = config_set(rest)
    if setting is None or not setting[0].lower().startswith("alias."):
        return None
    return setting[0][6:], setting[1]
