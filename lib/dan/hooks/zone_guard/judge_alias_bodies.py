from dan.hooks.session import Session
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny

_NESTED_BODIES = 10


def judge_alias_bodies(ctx: Session, bodies: list[tuple[str, dict[str, str]]], folder: str | None,
                       packages_only: bool) -> None:
    """Judges each `!` alias body as a command line run from `folder`, its git commands under the aliases paired with
    it. A body met again while it is being judged, with the same aliases, folder and packages_only, is skipped, so an
    alias that runs itself ends. Refuses aliases nested more than 10 bodies deep."""
    for body, aliases in bodies:
        key = body, tuple(sorted(aliases.items())), folder, packages_only
        if key in ctx.state.ALIAS_BODIES_JUDGED:
            continue
        if len(ctx.state.ALIAS_BODIES_JUDGED) >= _NESTED_BODIES:
            deny(f"{GIT_ROUTE}git alias body `{body}`: its `!` aliases run each other more than {_NESTED_BODIES} "
                 "deep, which the guard cannot follow; run the git commands the alias stands for by name")
        ctx.state.ALIAS_BODIES_JUDGED.add(key)
        carried, ctx.state.GIT_LINE_ALIASES = ctx.state.GIT_LINE_ALIASES, aliases
        try:
            ctx.check_command(ctx, body, folder, packages_only)
        finally:
            ctx.state.GIT_LINE_ALIASES = carried
            ctx.state.ALIAS_BODIES_JUDGED.discard(key)
