import re

from dan.hooks.words.glued_tilde import glued_tilde
from dan.hooks.zone_guard.quoted_tilde import quoted_tilde


def glued_operand(ctx, arg: str) -> str:
    if quoted_tilde(ctx, arg):
        return glued_tilde(arg)
    return re.sub(r"^(--[^=]+=|-[A-Za-z]+)~", r"\1./~", arg) if arg.startswith("-") else arg
