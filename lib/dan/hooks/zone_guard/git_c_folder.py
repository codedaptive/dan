from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.unknown_base import unknown_base
from dan.hooks.zone_guard.unknown_folder import unknown_folder
from dan.hooks.zone_guard.unread_tilde import unread_tilde


def git_c_folder(ctx, value: str, gcwd: str | None, literal: list[str]) -> tuple[str | None, list[str]]:
    if "$" in value:
        return None, []
    if unread_tilde(ctx, value):
        unknown_folder(ctx, value)
        if not quoted_tilde(ctx, value):
            return None, []
    elif unknown_base(ctx, value, gcwd):
        return None, []
    base = gcwd or ctx.SWT
    folders = [resolve(ctx, value, b) for b in literal]
    if quoted_tilde(ctx, value):
        folders += [resolve(ctx, glued_tilde(value), b) for b in [base, *literal]]
    return resolve(ctx, value, base), folders
