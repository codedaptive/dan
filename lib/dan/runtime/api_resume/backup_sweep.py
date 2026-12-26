from argparse import Namespace

from dan.model.text_without_credentials import text_without_credentials
from dan.model.without_credentials import without_credentials
from dan.paths.is_zone_head import is_zone_head
from dan.ports.session import Session
from dan.runtime.backup_remote import backup_remote
from dan.runtime.git import git, git_error_line
from dan.runtime.output import Output
from dan.runtime.sweep_plan import sweep_plan
from dan.runtime.team import Team


def _listing(session: Session, t: Team, remote: str) -> list[str]:
    result = git(session.ports, t.repo, "ls-remote", remote, "refs/backup/*", check=False)
    if result.returncode:
        Output.warn(session, f"Cannot list backups on {without_credentials(remote)}: "
                             f"{text_without_credentials(git_error_line(result))}")
        raise SystemExit(1)
    return result.stdout.splitlines()


def _copy_missing(session: Session, t: Team, target: str, missing: list[str]) -> None:
    local = {ref: ref.replace("refs/backup/", "refs/backup-sweep/", 1) for ref in missing}
    try:
        fetch = git(session.ports, t.repo, "fetch", "-q", "--no-tags", "origin",
                    *(f"{ref}:{temp}" for ref, temp in local.items()), check=False)
        if not fetch.returncode:
            git(session.ports, t.repo, "push", "-q", *(f"--force-with-lease={ref}:" for ref in missing), target,
                *(f"{temp}:{ref}" for ref, temp in local.items()), check=False)
    finally:
        for temp in local.values():
            git(session.ports, t.repo, "update-ref", "-d", temp)


def _kept_on_origin(ref: str) -> bool:
    return is_zone_head(ref.removeprefix("refs/backup/"))


def _preview(session: Session, target: str, delete: list[str], kept: dict[str, str]) -> None:
    shown = without_credentials(target)
    for ref in delete:
        Output.say_line(session, f"would delete {ref} from origin")
    for ref, reason in kept.items():
        if reason == "missing" and _kept_on_origin(ref):
            Output.say_line(session, f"would copy {ref} to {shown}; kept on origin")
        elif reason == "missing":
            Output.say_line(session, f"would copy {ref} to {shown}, then delete it from origin")
        else:
            Output.say_line(session, f"kept {ref} on origin: differs in {shown}")


def _delete(session: Session, t: Team, origin: list[str], delete: list[str]) -> int:
    listed = {ref: sha for sha, ref in map(str.split, origin)}
    leases = [f"--force-with-lease={ref}:{listed[ref]}" for ref in delete]
    push = git(session.ports, t.repo, "push", "-q", *leases, "origin", "--delete", *delete, check=False)
    remaining = {}
    if push.returncode:
        try:
            remaining = {ref: sha for sha, ref in map(str.split, _listing(session, t, "origin"))}
        except SystemExit:
            for ref in delete:
                Output.say_line(session, f"{ref}: could not re-list origin to confirm "
                                         f"({text_without_credentials(git_error_line(push))})")
            return push.returncode
    for ref in delete:
        if ref not in remaining:
            Output.say_line(session, f"deleted {ref} from origin")
        elif remaining[ref] == listed[ref]:
            Output.say_line(session, f"kept {ref} on origin: deleting it failed "
                                     f"({text_without_credentials(git_error_line(push))})")
        else:
            Output.say_line(session, f"kept {ref} on origin: changed on origin")
    return push.returncode


def _finish(session: Session, t: Team, target: str, origin: list[str], missing: list[str]) -> None:
    delete, kept = sweep_plan(origin, _listing(session, t, target))
    status = _delete(session, t, origin, delete) if delete else 0
    shown = without_credentials(target)
    for ref in missing:
        if ref not in kept and _kept_on_origin(ref):
            Output.say_line(session, f"copied {ref} to {shown}; kept on origin")
    reasons = {"missing": "not copied", "differs": f"differs in {shown}"}
    for ref, reason in kept.items():
        Output.say_line(session, f"kept {ref} on origin: {reasons[reason]}")
    if status:
        raise SystemExit(1)


def cmd_backup_sweep(session: Session, t: Team, args: Namespace) -> None:
    target, reason = backup_remote(session.ports, t, create=not args.dry_run)
    if reason:
        Output.warn(session, reason)
        raise SystemExit(1)
    if not target and (not args.dry_run or t.mirror_remote):
        Output.say_line(session, "backups are off")
        return
    origin = _listing(session, t, "origin")
    if not target:
        Output.say_line(session, "the private mirror does not exist yet")
        _preview(session, "the private mirror", *sweep_plan(origin, []))
        return
    delete, kept = sweep_plan(origin, _listing(session, t, target))
    if args.dry_run:
        _preview(session, target, delete, kept)
        return
    missing = [ref for ref, why in kept.items() if why == "missing"]
    if missing:
        _copy_missing(session, t, target, missing)
    _finish(session, t, target, origin, missing)
