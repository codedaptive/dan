from functools import partial

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.check_patch import check_patch
from dan.hooks.zone_guard.designer_seat import designer_seat
from dan.hooks.zone_guard.docs_seat import docs_seat
from dan.hooks.zone_guard.manifest_table import manifest_table
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.staff_refusal import staff_refusal
from dan.model.errors import Denied


def _judge_patch(ctx, path, cwd, how, literal=False, destructive=False):
    why = staff_refusal(ctx, resolve(ctx, path, cwd), destructive=destructive)
    if why:
        deny(f"{PKG_ROUTE}{how} {why}")


def check_staff_diff(ctx, cmd: str, args: list[str], cwd: str | None, stdin: object, process: bool,
                     envs: dict | None) -> None:
    if designer_seat(ctx):
        return
    reader = partial(check_git_apply, ctx, envs=envs) if cmd == "git" else partial(check_patch, ctx)
    strict = "workshop_files" in manifest_table(ctx) and not docs_seat(ctx)
    try:
        reader(args, cwd, stdin, process, judge=partial(_judge_patch, ctx), strict=strict)
    except Denied as error:
        if str(error).startswith(PKG_ROUTE):
            raise
        deny(f"{PKG_ROUTE}{error}")
