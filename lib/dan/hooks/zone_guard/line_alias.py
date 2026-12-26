from dan.hooks.zone_guard.zone_ref_config import zone_ref_config


def line_alias(ctx, words: list[str], folder: str | None) -> tuple[str, str] | None:
    alias = zone_ref_config(words[1:]) if words[:1] == ["config"] else None
    if alias:
        ctx.state._SET_ON_LINE.setdefault(alias[0].lower(), {})[folder] = alias[1]
    return alias
