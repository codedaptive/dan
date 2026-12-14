import json
import os

from dan.hooks.zone_guard.ccwuji_snapshot import ccwuji_snapshot

from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.load_state import load_state
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.runs_push import runs_push
from dan.hooks.zone_guard.save_state import save_state
from dan.transcripts.turn import last_reply, turn_lines

_TAIL_BYTES = 2_000_000


def mode_stop(ctx, d):
    """The Stop hook. First, before any check that returns early, a lane session with a cwd starts Wuji's snapshot of
    its request or attempt folder (ccwuji_snapshot: detached, so the 15 s Stop timeout never blocks the turn; a
    subagent's own end of turn is mode_subagent_stop's). Then the compact hand-off and the moot-note check below."""
    if lane_session(ctx) and d.get("cwd"):
        ccwuji_snapshot(ctx, d["cwd"])
    tr = d.get("transcript_path")
    if not tr:
        return
    lines = turn_lines(ctx.read_tail(tr, _TAIL_BYTES) or [])
    s = load_state(ctx)
    # 1. The handoff is written: codeteam runs /compact, then the resume line.
    if s.get("prompted") and not s.get("compact_sent"):
        # The hook can run before Claude Code has written the turn's last reply to the transcript (Kong, tessera
        # #6931, 2026-11-11: the handoff ended 'Run /compact now', the hook saw the reply before it, and /compact
        # never ran). Take the reply from the hook's input when given; otherwise read again for up to 3 s.
        last_text = str(d.get("last_assistant_message") or "") or last_reply(lines)
        deadline = ctx.ports.clock.now() + 3
        while "Run /compact now" not in last_text and ctx.ports.clock.now() < deadline:
            ctx.ports.clock.sleep(0.25)
            last_text = last_reply(turn_lines(ctx.read_tail(tr, _TAIL_BYTES) or []))
        if "Run /compact now" in last_text:
            s["compact_sent"] = ctx.ports.clock.now()
            save_state(ctx, s)
            log(ctx, "compact_now", "handoff posted")
            ctx.ports.proc.spawn_detached([ctx.CT_BIN, "compact-now", ctx.manifest, ctx.LANE, tr])
            return
    # 2. Work went out this turn with no moot note, and no park in the pending moot file, after it:
    # back once to file it. Work went out means a command that runs a push or a ledger close
    # (runs_push), not text that names one. A park is a Write, Edit or MultiEdit of PENDING_MOOT.
    if d.get("stop_hook_active") or not lane_session(ctx):
        return
    pending = ctx.ports.files.realpath(ctx.PENDING_MOOT) if ctx.PENDING_MOOT else None
    pushed, filed_after = False, False
    for line in lines:
        if '"tool_use"' not in line:
            continue
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if x.get("isSidechain"):
            continue
        content = (x.get("message") or {}).get("content", [])
        for c in content if isinstance(content, list) else []:
            if not isinstance(c, dict) or c.get("type") != "tool_use":
                continue
            if c.get("name") == "Bash" and runs_push((c.get("input") or {}).get("command", "")):
                pushed, filed_after = True, False
            elif "moot_file_memory" in c.get("name", "") or "moot_update_memory" in c.get("name", ""):
                if pushed:
                    filed_after = True
            elif c.get("name") in ("Write", "Edit", "MultiEdit") and pending:
                fp = ctx.expand(str((c.get("input") or {}).get("file_path") or ""))
                if pushed and os.path.isabs(fp) and ctx.ports.files.realpath(fp) == pending:
                    filed_after = True
    if pushed and not filed_after:
        log(ctx, "moot_note_missing", "push or close with no moot note")
        ctx.output(json.dumps({"decision": "block", "reason": (
            "You pushed or closed a request this turn and filed no moot note after it. Do your role "
            "file's Close step now: file the moot memory pair for this work (moot_file_memory: what "
            "changed in your zone, why, and what is left), then end your turn. If moot does not "
            f"answer, park the pair in `{ctx.PENDING_MOOT}` with Write or Edit instead, to be filed when "
            "moot answers.")}))
