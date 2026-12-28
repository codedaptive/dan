from dan.hooks.zone_guard.unread_value import unread_value


def line_home(ctx, envs: dict[str, str] | None = None) -> str | None:
    home = (ctx.state.ASSIGNED if envs is None else envs).get("HOME")
    return None if unread_value(home) or "~" in (home or "") else home
