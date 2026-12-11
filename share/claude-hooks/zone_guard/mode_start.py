import os
import time
from pathlib import Path

from zone_guard.active import active
from zone_guard.charter import charter
from zone_guard.charter_seat import charter_seat
from zone_guard.config import LANE, LANE_DIR, PENDING_MOOT, SWT, TEAM_ROOT, ZONE
from zone_guard.idle_mode import idle_mode
from zone_guard.lane_rule import lane_rule
from zone_guard.lane_session import lane_session
from zone_guard.log import log
from zone_guard.rule_text import rule_text
from zone_guard.save_state import save_state


def _owns_doc(rel):
    """True for <ZONE>_*.md in docs/reference, docs/_public/reference or docs/internal/reference
    (the rule is lane_walls')."""
    return lane_rule().owns_doc(rel)


def _zone_brief(source):
    zdir = Path(SWT) / ZONE
    spec = ""
    for f in (zdir / "docs" / "SPEC.md", zdir / "README.md"):
        if f.exists():
            body = "\n".join(f.read_text(errors="ignore").splitlines()[:40]).strip()
            spec = f"What this zone is (the first lines of `{os.path.relpath(f, SWT)}`):\n{body[:2500]}"
            break
    docs = []
    for sub in ("docs/reference", "docs/internal/reference"):
        ref = Path(SWT) / sub
        if ref.is_dir():
            docs += sorted(f"{sub}/{f.name}" for f in ref.glob("*.md") if _owns_doc(f"{sub}/{f.name}"))
    if docs:
        spec += ("\n\n" if spec else "") + "Your zone's SPEC and INTERFACE: " + ", ".join(f"`{d}`" for d in docs) + "."
    handoff = LANE_DIR / "ledger" / "reports" / "handoff.md"
    hand = (f"Your handoff file: `{handoff}` (written "
            f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(handoff.stat().st_mtime))})."
            if handoff.exists() else "No handoff file yet.")
    try:
        parked = PENDING_MOOT.exists() and PENDING_MOOT.read_text(errors="ignore").strip()
    except OSError:   # an unreadable park file must not break the brief
        parked = False
    product = TEAM_ROOT.name.removeprefix("team-") if TEAM_ROOT else "the product"
    parts = [f"## Your zone: `{ZONE}` ({LANE} lane, team {product})",
             "You are this zone's expert: its code, its SPEC and INTERFACE, its history in the moot memory "
             "chain and its place in the product. The repo is checked out whole only so the zone can build.",
             rule_text(), spec, hand,
             f"Moot pairs are parked in `{PENDING_MOOT}`: they wait for moot. File them when moot answers, "
             "then empty the file." if parked else "",
             "Notes: keep the moot memory chain as your role file directs: a moot memory pair for every request "
             + ("you close, and when codeteam prompts you at 70% of the compaction window, finish your step: once "
                "you are idle the loop types /refocus then /start-clean, then clears or ends this session." if idle_mode() == "clear" else
                "you close, and when codeteam prompts you at 70% of the compaction window, finish your step and end "
                "your turn: once you are idle the loop types /refocus, /prepare-for-compact, /compact and "
                "/recover-from-compact.")]
    if source == "compact":
        parts.append("You have just compacted. Before anything else, do steps 1-3 of "
                     ".claude/commands/recover-from-compact.md (find your handoff, walk back if needed, check "
                     "the repo), then carry on with the work in progress. Step 4's 'wait' does not apply to a "
                     "lane session.")
    return "\n\n".join(p for p in parts if p)


def _staff_start(source):
    """A staff session (no lane worktree): the charter again after a compaction, for the orchestrator and the
    designer only; nothing otherwise. It saves no state, and logs only when it shows the charter."""
    path, text = charter() if source == "compact" and charter_seat() else ("", "")
    if text:
        print(f"## Your product's charter (`{path}`), shown again after compaction:\n\n{text}")
        log("charter", path)


def mode_start(d):
    source = d.get("source", "")
    if not lane_session():
        _staff_start(source)
        return
    if source == "compact":
        save_state({"session": d.get("session_id", "")})
    if active():
        print(_zone_brief(source))
    elif source == "compact":
        handoff = LANE_DIR / "ledger" / "reports" / "handoff.md"
        print(f"You ({LANE} lane) have just compacted. Before anything else, do steps 1-3 of "
              ".claude/commands/recover-from-compact.md (find your handoff, walk back if needed, check the "
              f"repo), then carry on with the work in progress; step 4's 'wait' does not apply to a lane "
              f"session. Your handoff file: `{handoff}`.")
    log("brief", source)
