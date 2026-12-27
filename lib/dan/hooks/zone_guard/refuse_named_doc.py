from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.named_request_doc import named_request_doc


def refuse_named_doc(ctx, cmd: str, args: list[str], cwd: str | None, stdin: object, process: bool) -> None:
    if reason := named_request_doc(ctx, cmd, args, cwd, stdin, process):
        deny(PKG_ROUTE + reason)
