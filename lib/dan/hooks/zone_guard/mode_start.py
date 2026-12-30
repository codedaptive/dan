import os
from pathlib import Path

from dan.hooks.claude_session import claude_session
from dan.hooks.zone_guard.active import active
from dan.hooks.zone_guard.charter import charter
from dan.hooks.zone_guard.charter_seat import charter_seat

from dan.hooks.zone_guard.idle_mode import TURN_END_STEPS, idle_mode
from dan.hooks.zone_guard.lane_rule import lane_rule
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.proving_route import proving_route
from dan.hooks.zone_guard.rule_text import rule_text
from dan.hooks.zone_guard.save_state import save_state
from dan.hooks.zone_guard.staff_session import staff_session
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
            f"`{ctx.CT_BIN} handoff {ctx.manifest} --read`, walk back if needed, check the repo), "
            "then carry on with the work in progress")


def _charter_block(path, text):
    return f"## Your product's charter (`{path}`), shown again after compaction:\n\n{text}"


def _compact_recovery(ctx):
    path, text = charter(ctx)
    ctx.output("\n\n".join((
        _charter_block(path, text) if text else
        "You have just compacted. Before anything else, read your product's charter (the `charter` key of "
        f"`{ctx.manifest}` names its file when set); it could not be shown here. Do not invent it.",
        "Next, read your seat's own canonical TeamMemory record with this command, never a raw file: "
        f"`{ctx.CT_BIN} handoff {ctx.manifest} --read`",
        "Then, only if the team uses MOOT, read your own journal and then recall the memory relevant to your seat.",
        "Treat a handoff as unproven if it has no team field or names another team: reject it, and do not read a "
        "legacy record in its place. If your handoff is missing, unreadable, unproven or older than your last "
        "recorded completed turn, or an applicable MOOT recall fails, use the newest authorized prior local "
        "transcript of your own seat on this same team that an earlier seat-bound launch record names, for recall "
        "only, and say which source you used. Never find one by a global search, and never read another seat's "
        "transcript.",
        "Before acting on queued work, reconcile what you recovered with newer mail and instructions, the current "
        "spec and open records: the newest wins, and report what changed. Holds, freezes and pending questions "
        "stay in force. Do not repeat a send, answer, filing or landing that is already complete. The prior "
        "transcript is not proof that this recovery turn completed.",
    )))
    return path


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
            f"Run tests through `{proving_route(ctx)}`. "
            "The guard's main refusals: package managers, direct test runners, du and df, "
            "and edits to workshop files.")


def _zone_brief(ctx, source, recovered):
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
    parts = [*_zone_intro(ctx), _zone_spec(ctx), *start_memory(ctx, include_handoff=not recovered),
             f"Moot pairs are parked in `{ctx.PENDING_MOOT}`: they wait for moot. File them when moot answers, "
             "then empty the file." if parked else "",
             "Notes: keep the moot memory chain as your role file directs: a moot memory pair for every request "
             "you close, and when codeteam prompts you at 70% of the compaction window, " + steps]
    if source == "compact" and not recovered:
        parts.append(f"You {_recovery(ctx)}. Step 4's 'wait' does not apply to a lane session.")
    return "\n\n".join(p for p in parts if p)


def _staff_start(ctx, source, recovering):
    if recovering and staff_session(ctx):
        path = _compact_recovery(ctx)
    else:
        path, text = charter(ctx) if source == "compact" and charter_seat(ctx) else ("", "")
        if text:
            ctx.output(_charter_block(path, text))
    if path:
        log(ctx, "charter", path)


def mode_start(ctx, d):
    claude_session(ctx, d)
    source = d.get("source", "")
    recovering = source == "compact" and ctx.env.get("CODETEAM_RUNTIME") == "herdr"
    if not lane_session(ctx):
        _staff_start(ctx, source, recovering)
        return
    if recovering:
        _compact_recovery(ctx)
    if source == "compact":
        save_state(ctx, {"session": d.get("session_id", "")})
    if active(ctx) or ctx.ZONE == ".":
        ctx.output(_zone_brief(ctx, source, recovering))
    elif source == "compact" and not recovering:
        ctx.output(f"You ({ctx.LANE} lane) {_recovery(ctx)}; step 4's 'wait' does not apply to a lane session.")
    log(ctx, "brief", source)
