from dan.hooks.zone_guard.cd_folder import cd_folder


def launch_folders(ctx, word: str | None, cwd: str | None) -> tuple[str | None, ...]:
    """The folders a launcher's command is judged in: `cwd`, and the folder its option `word` names from there
    (cd_folder), None, the unknown folder, when `word` holds `$` or a backtick. Both, since npx runs its command in
    `cwd` under -C and --prefix, which move only where it finds its packages, and in the workspace's folder under
    -w. Only `cwd` when `word` is None or names it."""
    if word is None:
        return (cwd,)
    named = None if "$" in word or "`" in word else cd_folder(ctx, word, cwd or ctx.SWT, cwd)
    return tuple(dict.fromkeys((cwd, named)))
