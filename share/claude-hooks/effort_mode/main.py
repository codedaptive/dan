import json, os, sys

from effort_mode.config import STATE
from effort_mode.family import family
from effort_mode.ladders import ladders
from effort_mode.model_from_transcript import model_from_transcript
from effort_mode.rung import rung
from effort_mode.text_for import text_for

def main():
    d = json.load(sys.stdin)
    ev = d.get("hook_event_name"); sid = d.get("session_id", "x"); role = d.get("agent_type") or ""
    L = ladders()
    if not L or role not in L:
        return 0
    STATE.mkdir(parents=True, exist_ok=True); sf = STATE / f"{sid}.json"
    st = json.load(open(sf)) if sf.exists() else {}
    if ev == "SessionStart":
        level = os.environ.get("CODETEAM_EFFORT", ""); fam = family(d.get("model") or os.environ.get("CODETEAM_MODEL"))
        r = rung(L, role, fam, level)
        if not r: return 0
        json.dump({"level": level, "family": fam, "mode": r["mode"]}, open(sf, "w"))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text_for(level, r)}}))
    elif ev == "UserPromptSubmit":
        if st.get("mode"):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                  "additionalContext": f"Current mode: {st['mode']} (effort {st['level']}). End your turn with [Mode: {st['mode']}]."}}))
    elif ev == "Stop":
        level = ((d.get("effort") or {}).get("level") or os.environ.get("CLAUDE_EFFORT") or "").lower()
        fam = family(model_from_transcript(d.get("transcript_path", "")) or os.environ.get("CODETEAM_MODEL")) or st.get("family", "")
        if not level or (level == st.get("level") and fam == st.get("family")):
            return 0
        r = rung(L, role, fam, level)
        if not r:
            json.dump({"level": level, "family": fam, "mode": ""}, open(sf, "w")); return 0
        json.dump({"level": level, "family": fam, "mode": r["mode"]}, open(sf, "w"))
        if d.get("stop_hook_active"):
            return 0
        print(json.dumps({"decision": "block", "reason": text_for(level, r) + "\nAcknowledge the new mode in one line, then end your turn."}))
    return 0
