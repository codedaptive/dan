import os
import time
from pathlib import Path

from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.charter import charter
from dan.hooks.zone_guard.charter_seat import charter_seat

from dan.hooks.zone_guard.idle_mode import TURN_END_STEPS, idle_mode
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.rule_text import rule_text
from dan.hooks.zone_guard.save_state import save_state
from dan.paths.env_name import env_name
from dan.paths.handoff_path import handoff_path
from dan.paths.program_name import program_name


def _owns_doc(ctx, rel):
    """True for <ZONE>_*.md in docs/reference, docs/_public/reference or docs/internal/reference
    (the rule is lane_walls')."""
    return lane_rule(ctx).owns_doc(rel)


def _handoff(ctx):
    path = handoff_path(ctx.LANE_DIR / "ledger", read_exists=ctx.ports.files.exists)
    return path if ctx.ports.files.exists(path) else None


def _zone_brief(ctx, source):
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
    handoff = _handoff(ctx)
    hand = (f"Your handoff file: `{handoff}` (written "
            f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(ctx.ports.files.info(handoff).mtime))})."
            if handoff else "No handoff file yet.")
    try:
        parked = ctx.ports.files.exists(ctx.PENDING_MOOT) and ctx.ports.files.read_text(ctx.PENDING_MOOT, errors='ignore').strip()
    except OSError:
        parked = False
    product = ctx.TEAM_ROOT.name.removeprefix("team-") if ctx.TEAM_ROOT else "the product"
    if ctx.env.get(env_name("CODETEAM_RUNTIME")) == "herdr":
        steps = "finish your step and start no new one. " + TURN_END_STEPS
    elif idle_mode(ctx) == "clear":
        steps = ("finish your step: once you are idle the loop types /refocus then /start-clean, "
                 "then clears or ends this session.")
    else:
        steps = ("finish your step and end your turn: once you are idle the loop types /refocus, "
                 "/prepare-for-compact, /compact and /recover-from-compact.")
    parts = [f"## Your zone: `{ctx.ZONE}` ({ctx.LANE} lane, team {product})",
             "You are this zone's expert: its code, its SPEC and INTERFACE, its history in the moot memory "
             "chain and its place in the product. The repo is checked out whole only so the zone can build.",
             rule_text(ctx), spec, hand,
             f"Moot pairs are parked in `{ctx.PENDING_MOOT}`: they wait for moot. File them when moot answers, "
             "then empty the file." if parked else "",
             "Notes: keep the moot memory chain as your role file directs: a moot memory pair for every request "
             f"you close, and when {program_name('codeteam')} prompts you at 70% of the compaction window, " + steps]
    if source == "compact":
        parts.append("You have just compacted. Before anything else, do steps 1-3 of "
                     ".claude/commands/recover-from-compact.md (find your handoff, walk back if needed, check "
                     "the repo), then carry on with the work in progress. Step 4's 'wait' does not apply to a "
                     "lane session.")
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
    if active(ctx):
        ctx.output(_zone_brief(ctx, source))
    elif source == "compact":
        handoff = _handoff(ctx)
        ctx.output(f"You ({ctx.LANE} lane) have just compacted. Before anything else, do steps 1-3 of "
              ".claude/commands/recover-from-compact.md (find your handoff, walk back if needed, check the "
              f"repo), then carry on with the work in progress; step 4's 'wait' does not apply to a lane "
              "session." + (f" Your handoff file: `{handoff}`." if handoff else ""))
    log(ctx, "brief", source)
