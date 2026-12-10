host: object  # set by bin/codeteam-continue before this file runs: its globals, read at call time

__all__ = ('ERROR', 'SESSION', 'STATE', 'MAX_PER_HOUR', 'main')

ERROR = "Connection lost mid-response"
SESSION = host.os.environ.get("HERDR_SESSION", "codeteam")
STATE = host.HOME / "run" / "continue-state.json"
MAX_PER_HOUR = 5


def main():
    h = host.Herdr(host.SESSION)
    try:
        agents = h.agents()
    except host.HerdrError as e:
        host.log(f"herdr: {e}")
        return
    tmap = host.teams()
    st = host.json.loads(host.STATE.read_text()) if host.STATE.exists() else {}
    now = host.time.time()
    for a in agents:
        name = a.get("name") or ""
        status = a.get("agent_status")
        if status not in ("idle", "done"):
            continue
        product = next((p for p in sorted(tmap, key=len, reverse=True) if name.startswith(p + "-")), None)
        if not product or host.stopped(tmap[product]):
            continue
        rec = st.setdefault(name, {"nudged_at_completion": None, "times": []})
        done_n = a.get("completion_seq")
        if done_n is not None and rec.get("nudged_at_completion") == done_n:
            continue                    # already nudged for this ended turn
        try:
            text = h.agent_screen(name, lines=40)
        except host.HerdrError:
            continue
        if not text or not any(host.ERROR in l for l in host.last_lines_above_box(text)):
            continue
        if host.screen_mod.draft(text):      # someone is typing in it
            continue
        rec["times"] = [t for t in rec.get("times", []) if now - t < 3600]
        if len(rec["times"]) >= host.MAX_PER_HOUR:
            if not rec.get("alerted"):
                rec["alerted"] = True
                h.notify(f"codeteam: {name} keeps losing its connection",
                         f"{host.MAX_PER_HOUR} 'continue' nudges in an hour; codeteam-continue has stopped nudging it.")
                host.log(f"{name}: {host.MAX_PER_HOUR} nudges in an hour; stopped, Bob notified")
            continue
        if owner := host.owner_refused(h, product, name):
            rec["unknown_owner"] = owner    # the refusal's record, beside its continue.log line; no nudge recorded
            continue
        rec.pop("unknown_owner", None)
        try:
            h.agent_prompt(name, "continue")
        except host.HerdrError as e:
            host.log(f"{name}: prompt refused: {e}")
            continue
        rec.update({"nudged_at_completion": done_n, "alerted": False})
        rec["times"].append(now)
        host.log(f"{name}: '{host.ERROR}' was its last output; typed continue")
    host.STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = host.STATE.with_suffix(".tmp")
    tmp.write_text(host.json.dumps(st, indent=1))
    tmp.replace(host.STATE)
