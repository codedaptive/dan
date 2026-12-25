from dan.hooks.words.deny import deny


def refuse_nul_names(tool, sources, found):
    """Refuses, naming the source, the first of `sources` whose names in `found` (one list or None per source, as
    patch_diff_names and git_diff_names give them) hold a NUL byte: resolve() cannot judge such a name, so the guard
    refuses it here, before any check_write. `tool` begins the refusal ("patch", "git apply")."""
    nul = next((s for s, names in zip(sources, found) if names and any("\0" in n for n in names)), None)
    if nul is not None:
        deny(f"{tool} reading `{nul}`: a diff header name holding a NUL byte; remove NUL bytes from diff header names")
