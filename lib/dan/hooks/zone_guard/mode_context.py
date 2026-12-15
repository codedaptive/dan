import json
import time


from dan.hooks.zone_guard.hotfix_notice import hotfix_notice
from dan.hooks.zone_guard.idle_mode import TURN_END_STEPS, idle_mode
from dan.hooks.zone_guard.load_state import load_state
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.save_state import save_state
from dan.hooks.zone_guard.shell_writes_check import shell_writes_check
from dan.timefmt.display import clock_text

_COMPACT_STEPS = ("Then end your turn. Once you are idle with nothing running, the loop types, one per turn, "
                  "/refocus (read and follow .claude/skills/refocus/SKILL.md: the four-part report as your whole "
                  "message), then /prepare-for-compact (read and follow .claude/commands/prepare-for-compact.md: "
                  "the handoff), then /compact (it keeps the Refocus report and the handoff), then "
                  "/recover-from-compact (read and follow .claude/commands/recover-from-compact.md); follow each "
                  "as it comes and do not run them yourself before then.")
_CLEAR_STEPS = ("Once you are idle with nothing running, the loop types /refocus (read and follow "
                ".claude/skills/refocus/SKILL.md: the four-part report as your whole message), then /start-clean "
                "with your seat's handoff key (read and follow .claude/commands/start-clean.md: the cold-start "
                "handoff, filed to the team's memory); follow each as it comes and do not run them yourself before then. Then "
                "the loop clears this session and resumes it from that handoff if you are staff, or ends it if you "
                "are a lane; if the handoff cannot be confirmed, it compacts the session instead.")


def _context_tokens(ctx, transcript):
    for line in reversed(ctx.read_tail(transcript, 600_000) or []):
        if '"usage"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") != "assistant" or d.get("isSidechain"):
            continue
        u = (d.get("message") or {}).get("usage") or {}
        return sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                 "cache_creation_input_tokens", "output_tokens"))
    return None


def _compact_text(ctx, d):
    """The context check's text for the session's own call once it is at PREPARE_AT of its window, once per session;
    else None."""
    if d.get("agent_id"):
        return None   # a subagent's tool call; the session's own context is what is measured
    tr = d.get("transcript_path")
    if not tr:
        return None
    used = _context_tokens(ctx, tr)
    window = int(ctx.env.get("CODETEAM_CTX_WINDOW") or 200000)
    if not used:
        return None
    old = load_state(ctx)
    s = dict(old)
    sid = d.get("session_id", "")
    if s.get("session") != sid or used < window * 0.4:
        s = {"session": sid}          # a new session, or it has compacted since
    if used < window * ctx.PREPARE_AT or s.get("prompted"):
        if s != old:
            save_state(ctx, s)
        return None
    pct = round(100 * used / window)
    s.update(prompted=ctx.ports.clock.now(), at=used)
    save_state(ctx, s)
    hhmm = clock_text(time.localtime(ctx.ports.clock.now()))
    # Not posted as an inbox message (2026-10-23): unread mail makes codeteam's wake relaunch a
    # sleeping lane, which is how team-aimodel's lanes came back after Bob had stopped them.
    log(ctx, "prepare", f"{pct}% of {window}")
    if ctx.env.get("CODETEAM_RUNTIME") == "herdr":
        steps = TURN_END_STEPS
    else:
        steps = _CLEAR_STEPS if idle_mode(ctx) == "clear" else _COMPACT_STEPS
    return (f"Context check ({hhmm}): your context is at {pct}% of its {window // 1000}k window and "
            "compacts on its own at 100%. Finish the step you are on and start no new one. "
            + steps)


def mode_context(ctx, d):
    # The shell-write check runs first, for subagents too: their Bash calls write as the session's own do.
    block = shell_writes_check(ctx, d)
    # Spec §22 step 5: a lead gets no mail, so land's notice for its request is shown to it once at its next tool
    # call in its request folder; that call's context is not measured.
    text = hotfix_notice(ctx, d) or _compact_text(ctx, d)
    out = {"decision": "block", "reason": block} if block else {}
    if text:
        out["hookSpecificOutput"] = {"hookEventName": "PostToolUse", "additionalContext": text}
    if out:
        ctx.output(json.dumps(out))
