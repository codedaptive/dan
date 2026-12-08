import json
import os
import subprocess
import time

from zone_guard.ccwuji_snapshot import ccwuji_snapshot
from zone_guard.config import CT_BIN, LANE, PENDING_MOOT
from zone_guard.history_ccwuji import history_ccwuji
from zone_guard.lane_session import lane_session
from zone_guard.load_state import load_state
from zone_guard.log import log
from zone_guard.manifest import manifest
from zone_guard.runs_push import runs_push
from zone_guard.save_state import save_state
from zone_guard.tail_lines import tail_lines
from zone_guard.team_manifest import team_manifest


def _turn_lines(transcript):
    """Transcript lines since the last prompt the session was given."""
    lines = tail_lines(transcript, 2_000_000)
    start = 0
    for i, line in enumerate(lines):
        if '"user"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        c = (d.get("message") or {}).get("content")
        if d.get("type") == "user" and not d.get("isSidechain") and (
                isinstance(c, str) or (isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "text" for x in c))):
            start = i
    return lines[start:]


def _last_reply(lines):
    """The text of the last main-thread assistant record with text among the turn's lines; "" when none."""
    for line in reversed(lines):
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if x.get("type") == "assistant" and not x.get("isSidechain"):
            content = (x.get("message") or {}).get("content", [])
            parts = [c.get("text", "") for c in content if isinstance(c, dict)] if isinstance(content, list) else [str(content)]
            text = " ".join(parts)
            if text.strip():
                return text
    return ""


def mode_stop(d):
    """The Stop hook. On a ccwuji team, first, before any check that returns early, a lane session starts Wuji's
    snapshot of its request or attempt folder (ccwuji_snapshot: detached, so the 15 s Stop timeout never blocks the turn;
    only a session's Stop runs it, as no SubagentStop hook is wired, v2/smoke/claude/settings.json). Then the compact
    hand-off and the moot-note check below."""
    if lane_session() and history_ccwuji(team_manifest()) and d.get("cwd"):
        ccwuji_snapshot(d["cwd"])
    tr = d.get("transcript_path")
    if not tr:
        return
    lines = _turn_lines(tr)
    s = load_state()
    # 1. The handoff is written: codeteam runs /compact, then the resume line.
    if s.get("prompted") and not s.get("compact_sent"):
        # The hook can run before Claude Code has written the turn's last reply to the transcript (Kong, tessera
        # #6931, 2026-11-11: the handoff ended 'Run /compact now', the hook saw the reply before it, and /compact
        # never ran). Take the reply from the hook's input when given; otherwise read again for up to 3 s.
        last_text = str(d.get("last_assistant_message") or "") or _last_reply(lines)
        deadline = time.time() + 3
        while "Run /compact now" not in last_text and time.time() < deadline:
            time.sleep(0.25)
            last_text = _last_reply(_turn_lines(tr))
        if "Run /compact now" in last_text:
            s["compact_sent"] = time.time()
            save_state(s)
            log("compact_now", "handoff posted")
            subprocess.Popen([CT_BIN, "compact-now", manifest(), LANE, tr],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return
    # 2. Work went out this turn with no moot note, and no park in the pending moot file, after it:
    # back once to file it. Work went out means a command that runs a push or a ledger close
    # (runs_push), not text that names one. A park is a Write, Edit or MultiEdit of PENDING_MOOT.
    if d.get("stop_hook_active") or not lane_session():
        return
    pending = os.path.realpath(PENDING_MOOT) if PENDING_MOOT else None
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
                fp = os.path.expanduser(str((c.get("input") or {}).get("file_path") or ""))
                if pushed and os.path.isabs(fp) and os.path.realpath(fp) == pending:
                    filed_after = True
    if pushed and not filed_after:
        log("moot_note_missing", "push or close with no moot note")
        print(json.dumps({"decision": "block", "reason": (
            "You pushed or closed a request this turn and filed no moot note after it. Do your role "
            "file's Close step now: file the moot memory pair for this work (moot_file_memory: what "
            "changed in your zone, why, and what is left), then end your turn. If moot does not "
            f"answer, park the pair in `{PENDING_MOOT}` with Write or Edit instead, to be filed when "
            "moot answers.")}))
