from dan.hooks.session import Session
from dan.hooks.zone_guard.config_alias import config_alias
from dan.hooks.zone_guard.option_aliases import option_aliases


def alias_expansion(ctx: Session, name: str, lookup: dict[str, str], folder: str, args: list[str],
                    envs: dict[str, str], extra: list[str], sources: list[str], given: list[str]) -> str | None:
    key = name.lower()
    if not sources and key in lookup:
        return lookup[key]
    configured = config_alias(ctx, name, folder, args, envs, extra)
    if sources:
        fixed, _ = option_aliases(given + extra, envs, argv_only=True, after_include=True)
        if key in fixed:
            return fixed[key]
    return ctx.state._SET_ON_LINE.get(key, configured)
