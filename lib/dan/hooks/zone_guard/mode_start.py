import os
from pathlib import Path

from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.charter import charter
from dan.hooks.zone_guard.charter_seat import charter_seat

from dan.hooks.zone_guard.idle_mode import TURN_END_STEPS, idle_mode
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.route_for_tests import route_for_tests
from dan.hooks.zone_guard.rule_text import rule_text
from dan.hooks.zone_guard.save_state import save_state
from dan.hooks.zone_guard.start_memory import start_memory
from dan.hooks.zone_guard.walls import walls


def _owns_doc(ctx, rel):
    """True for <ZONE>_*.md in docs/reference, docs/_public/reference or docs/internal/reference
    (the rule is lane_walls')."""
    return lane_rule(ctx).owns_doc(rel)


def _zone_spec(ctx):
    zdir = Path(ctx.SWT) / ctx.ZONE
    spec = ""
    for f in (zdir / "docs" / "SPEC.md", zdir / "README.md"):
        if ctx.ports.files.exists(f):
            body = "\n".join(ctx.ports.files.read_text(f, errors='ignore').splitlines()[:40]).strip()
            spec = f"What this zone is (the first lines of `{os.path.relpath(f, ctx.SWT)}`):\n{body[:2500]}"
            break
    docs = []
    for sub in ("docs/reference", "docs/internal/reference"):
        ref = Path(ctx.SWT) / sub
        if ctx.isdir(ref):
            docs += sorted(f"{sub}/{f.name}" for f in map(Path, ctx.ports.files.glob(str(ref / "*.md"))) if _owns_doc(ctx, f"{sub}/{f.name}"))
    if docs:
        spec += ("\n\n" if spec else "") + "Your zone's SPEC and INTERFACE: " + ", ".join(f"`{d}`" for d in docs) + "."
    return spec


def _recovery(ctx):
    return ("have just compacted. Before anything else, do steps 1-3 of "
            ".claude/commands/recover-from-compact.md (read your handoff with "
            f"`codeteam2 handoff {ctx.manifest} --read`, walk back if needed, check the repo), "
            "then carry on with the work in progress")


def _zone_intro(ctx):
    product = ctx.TEAM_ROOT.name.removeprefix("team-") if ctx.TEAM_ROOT else "the product"
    zone = f"`{ctx.ZONE}`"
    expert = ("You are this zone's expert: its code, its SPEC and INTERFACE, its history in the moot memory "
              "chain and its place in the product.")
    if ctx.ZONE == ".":
        zone = f"the whole repository ({zone})"
    else:
        expert += " The repo is checked out whole only so the zone can build."
    return [f"## Your zone: {zone} ({ctx.LANE} lane, team {product})", expert,
            rule_text(ctx) if ctx.ZONE != "." or walls(ctx) else _unwalled_notice(ctx)]


def _unwalled_notice(ctx):
    return (f"You work for the {ctx.LANE} lane on the whole repository. "
            f"Run tests through `{route_for_tests(ctx)}`. "
            "The guard's main refusals: package managers, direct test runners, du and df, "
            "and edits to workshop files.")


def _zone_brief(ctx, source):
    try:
        parked = ctx.ports.files.exists(ctx.PENDING_MOOT) and ctx.ports.files.read_text(ctx.PENDING_MOOT, errors='ignore').strip()
    except OSError:
        parked = False
    if ctx.env.get("CODETEAM_RUNTIME") == "herdr":
        steps = "finish your step and start no new one. " + TURN_END_STEPS
    elif idle_mode(ctx) == "clear":
        steps = ("finish your step: once you are idle the loop types /refocus then /start-clean, "
                 "then clears or ends this session.")
    else:
        steps = ("finish your step and end your turn: once you are idle the loop types /refocus, "
                 "/prepare-for-compact, /compact and /recover-from-compact.")
    parts = [*_zone_intro(ctx), _zone_spec(ctx), *start_memory(ctx),
             f"Moot pairs are parked in `{ctx.PENDING_MOOT}`: they wait for moot. File them when moot answers, "
             "then empty the file." if parked else "",
             "Notes: keep the moot memory chain as your role file directs: a moot memory pair for every request "
             "you close, and when codeteam prompts you at 70% of the compaction window, " + steps]
    if source == "compact":
        parts.append(f"You {_recovery(ctx)}. Step 4's 'wait' does not apply to a lane session.")
    return "\n\n".join(p for p in parts if p)


def _staff_start(ctx, source):
    """A staff session (no lane worktree): the charter again after a compaction, for the orchestrator and the
    designer only; nothing otherwise. It saves no state, and logs only when it shows the charter."""
    path, text = charter(ctx) if source == "compact" and charter_seat(ctx) else ("", "")
    if text:
        ctx.output(f"## Your product's charter (`{path}`), shown again after compaction:\n\n{text}")
        log(ctx, "charter", path)


def mode_start(ctx, d):
    source = d.get("source", "")
    if not lane_session(ctx):
        _staff_start(ctx, source)
        return
    if source == "compact":
        save_state(ctx, {"session": d.get("session_id", "")})
    if active(ctx) or ctx.ZONE == ".":
        ctx.output(_zone_brief(ctx, source))
    elif source == "compact":
        ctx.output(f"You ({ctx.LANE} lane) {_recovery(ctx)}; step 4's 'wait' does not apply to a lane session.")
    log(ctx, "brief", source)
