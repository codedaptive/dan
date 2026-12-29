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
    subagent's own end of turn is mode_subagent_stop's). Then the compact hand-off and the moot-note check, which a
    Codex seat only records as disabled."""
    if lane_session(ctx) and d.get("cwd"):
        ccwuji_snapshot(ctx, d["cwd"])
    tr = d.get("transcript_path")
    if not tr:
        return
    codex = d.get("harness") == "codex"
    lines = [] if codex else turn_lines(ctx.read_tail(tr, _TAIL_BYTES) or [])
    if _compact_handoff(ctx, d, tr, codex, lines) or d.get("stop_hook_active") or not lane_session(ctx):
        return
    if codex:
        log(ctx, "moot_note_disabled", f"session_id={d.get('session_id')}: moot_note is disabled on a Codex seat")
    else:
        _moot_note(ctx, lines)


def _reply(ctx, tr, codex):
    if not codex:
        return last_reply(turn_lines(ctx.read_tail(tr, _TAIL_BYTES) or []))
    turn = ctx.read_codex_turn(ctx.ports.files, tr)
    return turn.reply if turn else ""


def _compact_handoff(ctx, d, tr, codex, lines):
    """Once the prompted handoff is written, codeteam runs /compact, then the resume line. True when that started.

    The hook can run before the turn's last reply is in the transcript, so the hook input's reply is taken when given;
    otherwise the transcript is read again for up to 3 s."""
    s = load_state(ctx)
    if not s.get("prompted") or s.get("compact_sent"):
        return False
    last_text = str(d.get("last_assistant_message") or "") or (_reply(ctx, tr, codex) if codex else last_reply(lines))
    deadline = ctx.ports.clock.now() + 3
    while "Run /compact now" not in last_text and ctx.ports.clock.now() < deadline:
        ctx.ports.clock.sleep(0.25)
        last_text = _reply(ctx, tr, codex)
    if "Run /compact now" not in last_text:
        return False
    s["compact_sent"] = ctx.ports.clock.now()
    save_state(ctx, s)
    log(ctx, "compact_now", "handoff posted")
    ctx.ports.proc.spawn_detached([ctx.CT_BIN, "compact-now", ctx.manifest, ctx.LANE, tr])
    return True


def _moot_note(ctx, lines):
    """Send the session back once when work went out this turn with no moot note, or park in the pending moot file,
    after it. Work went out means a command that runs a push or a ledger close (runs_push), not text that names
    one."""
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
