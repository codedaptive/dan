import json
import os
import time

from zone_guard.config import PREPARE_AT
from zone_guard.load_state import load_state
from zone_guard.log import log
from zone_guard.save_state import save_state
from zone_guard.tail_lines import tail_lines


def _context_tokens(transcript):
    for line in reversed(tail_lines(transcript)):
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


def mode_context(d):
    if d.get("agent_id"):
        return   # a subagent's tool call; the session's own context is what is measured
    tr = d.get("transcript_path")
    if not tr:
        return
    used = _context_tokens(tr)
    window = int(os.environ.get("CODETEAM_CTX_WINDOW") or 200000)
    if not used:
        return
    old = load_state()
    s = dict(old)
    sid = d.get("session_id", "")
    if s.get("session") != sid or used < window * 0.4:
        s = {"session": sid}          # a new session, or it has compacted since
    if used < window * PREPARE_AT or s.get("prompted"):
        if s != old:
            save_state(s)
        return
    pct = round(100 * used / window)
    s.update(prompted=time.time(), at=used)
    save_state(s)
    hhmm = time.strftime("%H:%M")
    text = (f"Context check ({hhmm}): your context is at {pct}% of its {window // 1000}k window and "
            "compacts on its own at 100%. Finish the step you are on and start no new one. Then, in this "
            "order (Bob, 2026-11-04): first /refocus (read and follow .claude/skills/refocus/SKILL.md: the "
            "four-part report as your whole message), then /prepare-for-compact (read and follow "
            ".claude/commands/prepare-for-compact.md: the handoff). When you end with 'Ready. Run /compact now.', "
            "codeteam runs /compact, keeping the Refocus report and the handoff, and then tells you to resume.")
    # Not posted as an inbox message (2026-10-23): unread mail makes codeteam's wake relaunch a
    # sleeping lane, which is how team-aimodel's lanes came back after Bob had stopped them.
    log("prepare", f"{pct}% of {window}")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))
