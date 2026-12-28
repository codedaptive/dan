from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.line_home import line_home
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.unknown_base import unknown_base
from dan.hooks.zone_guard.unknown_folder import unknown_folder
from dan.hooks.zone_guard.unplaced_word import unplaced_word
from dan.hooks.zone_guard.unread_tilde import unread_tilde


def _placed(ctx, value, gcwd, literal, envs):
    base = gcwd or ctx.SWT
    alternatives = []
    unknown = False
    if quoted_tilde(ctx, value):
        alternatives.append(glued_tilde(value))
    elif value.startswith("~") and not unplaced_word(value):
        homes = (line_home(ctx), None, line_home(ctx, envs), line_home(ctx, ctx.state.EXPORTED))
        value, *alternatives = [value if home is None else ctx.ports.files.expand_home(value, home)
                                for home in dict.fromkeys(homes)]
        unknown = unknown_base(ctx, value, gcwd)
    folders = [resolve(ctx, value, b) for b in literal]
    folders.extend(resolve(ctx, path, b) for path in alternatives for b in [base, *literal])
    return None if unknown else resolve(ctx, value, base), list(dict.fromkeys(folders))


def git_c_folder(ctx, value: str, gcwd: str | None, literal: list[str],
                 envs: dict[str, str]) -> tuple[str | None, list[str]]:
    if "$" in value:
        return None, []
    if unread_tilde(ctx, value):
        unknown_folder(ctx, value)
        if not quoted_tilde(ctx, value):
            return None, []
    elif unknown_base(ctx, value, gcwd):
        return None, []
    return _placed(ctx, value, gcwd, literal, envs)
