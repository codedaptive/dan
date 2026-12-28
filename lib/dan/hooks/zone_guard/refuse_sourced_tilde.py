from dan.hooks.session import Session
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.git_options import git_options
from dan.hooks.zone_guard.designer_seat import designer_seat


def refuse_sourced_tilde(ctx: Session, args: list[str]) -> None:
    if not getattr(ctx.state, "SOURCED", False) or not (ctx.ORC_ZONE or designer_seat(ctx)):
        return
    for option, value in git_options(["git", *args])[0]:
        if option == "-C" and value.startswith("~"):
            deny(f"{GIT_ROUTE}git -C `{value}` after a source on the line: the sourced file can set HOME, "
                 f"so the guard cannot tell which folder `{value}` is; write the folder out in place of `~`")
