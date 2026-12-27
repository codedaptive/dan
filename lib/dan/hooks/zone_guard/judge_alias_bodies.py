from dan.hooks.session import Session


def judge_alias_bodies(ctx: Session, bodies: list[tuple[str, dict[str, str]]], folder: str | None,
                       packages_only: bool) -> None:
    """Judges each `!` alias body as a command line run from `folder`, its git commands under the aliases paired with
    it. A body met again while it is being judged, with the same aliases, folder and packages_only, is skipped, so an
    alias that runs itself ends."""
    for body, aliases in bodies:
        key = body, tuple(sorted(aliases.items())), folder, packages_only
        if key in ctx.state.ALIAS_BODIES_JUDGED:
            continue
        ctx.state.ALIAS_BODIES_JUDGED.add(key)
        carried, ctx.state.GIT_LINE_ALIASES = ctx.state.GIT_LINE_ALIASES, aliases
        try:
            ctx.check_command(ctx, body, folder, packages_only)
        finally:
            ctx.state.GIT_LINE_ALIASES = carried
            ctx.state.ALIAS_BODIES_JUDGED.discard(key)
