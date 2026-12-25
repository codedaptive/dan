from dan.hooks.zone_guard.check_git_apply import check_git_apply
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.git_routed import git_routed
from dan.model.errors import Denied


def routed_git_apply(ctx, args: list[str], cwd: str | None, stdin: object, process: bool, envs: dict) -> None:
    """check_git_apply, with a refusal of its own reading of the patch sent to GIT_ROUTE. A target's refusal by
    check_write, and one that already names a route, keep their text."""
    from_write = []

    def judge(path, base, how, literal=False):
        try:
            check_write(ctx, path, base, how, literal=literal)
        except Denied as error:
            from_write.append(error)
            raise

    try:
        check_git_apply(ctx, args, cwd, stdin, process, judge=judge, envs=envs)
    except Denied as error:
        if error in from_write:
            raise
        raise git_routed(error) from None
