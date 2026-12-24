from pathlib import Path

from dan.hooks.harness_guard.team_root import team_root
from dan.hooks.session import Session
from dan.hooks.zone_guard.memory_agent import memory_agent
from dan.hooks.zone_guard.memory_path import memory_path
from dan.hooks.zone_guard.memory_refusal import memory_refusal
from dan.model.session_key import session_key


def _own_home(ctx):
    scratch = ctx.env.get("CLAUDE_CODE_TMPDIR")
    return ctx.resolved(scratch).parent if scratch else None


def _old_handoff(ctx: Session, path: str, name: str) -> tuple[str, str]:
    unknown = ("old-handoff", name)
    try:
        session = ctx.ports.team.session(name)
        if session is None:
            return unknown
        home = session.home
        if home is None:
            return unknown
        if str(ctx.resolved(home)).casefold() != str(ctx.resolved(Path(path).parents[2])).casefold():
            return unknown
        return "handoff", session.key
    except Exception:
        return unknown


def memory_file_refusal(ctx: Session, path: str, how: str) -> str | None:
    if "ledger" not in path.casefold():
        return None
    root = ctx.resolved(ctx.TEAM_ROOT) if ctx.TEAM_ROOT else team_root(ctx)
    seat = session_key(ctx.env) or ""
    found = memory_path(
        path, team_home=root / "team" if root else None, devlop=root.parent if root else None,
        own_home=_own_home(ctx), seat=seat,
    )
    if found is None:
        if root is None and "/team/ledger/" in (path + "/").casefold():
            return (f"`{path}` is under a team's ledger, and the guard cannot find the team's root "
                    f"from `{ctx.MANIFEST}`, so it refuses it (herdr-core §10.8.3)")
        return None
    if found[0] == "old-handoff":
        found = _old_handoff(ctx, path, found[1])
    return memory_refusal(
        found, path, how, seat, memory_agent(ctx),
        lambda scope, kind, action, **kw: ctx.ports.memory_check(scope, kind, action, **kw),
    )
