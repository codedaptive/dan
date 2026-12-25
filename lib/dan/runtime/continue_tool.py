from __future__ import annotations

import json
from datetime import datetime
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.manifest import reader
from dan.manifest.v54_refusal import v54_refusal
from dan.model.errors import HerdrError
from dan.paths.program_name import program_name
from dan.ports.session import ContinuePorts


def log(ports: ContinuePorts, msg):
    ports.files.ensure_folder(ports.log.parent)
    ports.files.append(ports.log, f"{datetime.fromtimestamp(ports.clock.now()).strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")


def teams(ports: ContinuePorts):
    """product -> team folder, for every manifest."""

    out = {}
    for m in ports.files.glob(ports.home / 'teams', '*.toml'):
        try:
            d = reader.loads(ports.files.read_text(m))
            if v54_refusal(d) is not None:
                continue
        except Exception:
            continue
        root = Path(ports.files.expanduser(d.get("worktree_root") or f"~/devlop/team-{d.get('product', m.stem)}"))
        out[d.get("product", m.stem)] = root / "team"
    return out


def stopped(ports: ContinuePorts, team_dir):
    return ports.files.exists(team_dir / 'HALTED') or ports.files.exists(team_dir / 'v2' / 'down')


TAIL = 6            # non-empty lines above the input box that count as "the last thing it printed"


def last_lines_above_box(ports: ContinuePorts, text):
    """The non-empty plain lines above the session's input box (the line starting with ❯ between rules)."""
    plains = [ports.plain(x) for x in text.splitlines()]
    box = None
    for i in range(len(plains) - 1, -1, -1):
        if plains[i].lstrip().startswith(ports.prompt):
            box = i
            break
    above = plains[:box] if box is not None else plains
    lines = [l.strip() for l in above if l.strip() and not set(l.strip()) <= set("─━—-▔▁ ")]
    return lines[-TAIL:]


def owner_refused(ports: ContinuePorts, h, product: str, name: str) -> str | None:
    """The strict identity check before "continue" is typed into agent `name` of the team whose product is `product`
    (SPEC-gortex-additions-2026-11-28, section 3): None when herdr's pid and birth token for the session equal the
    identity its team's state recorded, else "unknown owner: <pid>" ("?" when herdr reports none) and nothing may
    be typed. A session with no recorded identity is refused. No team or no session for the name:
    "unknown owner: ?", with no identity read. main.py stores the returned text as the entry's `unknown_owner`.
    Each manifest's `product` is read alone, and only the matching one is built as a Team. A manifest that does
    not load is skipped: this runs from cron, and one bad manifest must not stop the sweep."""
    for manifest in sorted(ports.files.glob(ports.home / 'teams', '*.toml')):
        try:
            m = reader.loads(ports.files.read_text(manifest))
            if v54_refusal(m) is not None or m.get("product") != product:
                continue
            t = ports.open_team(str(manifest))
        except (SystemExit, Exception):
            continue
        s = t.session(name)
        if s is None:
            break
        rec = t.load_state().get(s.key, {})
        return ports.identity_refused(SimpleNamespace(herdr=h, log=partial(log, ports), clock=t.ports.clock), s, dict(rec), "continue")
    log(ports, f"continue {name}: unknown owner: ?; no team session for this agent, so nothing sent")
    return "unknown owner: ?"


ERROR = "Connection lost mid-response"


MAX_PER_HOUR = 5


def main(ports: ContinuePorts):
    h = ports.open_panes(ports.session)
    try:
        agents = h.agents()
    except HerdrError as e:
        log(ports, f"herdr: {e}")
        return
    tmap = teams(ports)
    st = json.loads(ports.files.read_text(ports.state)) if ports.files.exists(ports.state) else {}
    now = ports.clock.now()
    for a in agents:
        name = a.get("name") or ""
        status = a.get("agent_status")
        if status not in ("idle", "done"):
            continue
        product = next((p for p in sorted(tmap, key=len, reverse=True) if name.startswith(p + "-")), None)
        if not product or stopped(ports, tmap[product]):
            continue
        rec = st.setdefault(name, {"nudged_at_completion": None, "times": []})
        done_n = a.get("completion_seq")
        if done_n is not None and rec.get("nudged_at_completion") == done_n:
            continue                    # already nudged for this ended turn
        try:
            text = h.agent_screen(name, lines=40)
        except HerdrError:
            continue
        if not text or not any(ERROR in l for l in last_lines_above_box(ports, text)):
            continue
        if ports.draft(text):      # someone is typing in it
            continue
        rec["times"] = [t for t in rec.get("times", []) if now - t < 3600]
        if len(rec["times"]) >= MAX_PER_HOUR:
            if not rec.get("alerted"):
                rec["alerted"] = True
                h.notify(f"{program_name('codeteam')}: {name} keeps losing its connection",
                         f"{MAX_PER_HOUR} 'continue' nudges in an hour; "
                         f"{program_name('codeteam-continue')} has stopped nudging it.")
                log(ports, f"{name}: {MAX_PER_HOUR} nudges in an hour; stopped, Bob notified")
            continue
        if owner := owner_refused(ports, h, product, name):
            rec["unknown_owner"] = owner    # the refusal's record, beside its continue.log line; no nudge recorded
            continue
        rec.pop("unknown_owner", None)
        try:
            h.agent_prompt(name, "continue")
        except HerdrError as e:
            log(ports, f"{name}: prompt refused: {e}")
            continue
        rec.update({"nudged_at_completion": done_n, "alerted": False})
        rec["times"].append(now)
        log(ports, f"{name}: '{ERROR}' was its last output; typed continue")
    ports.files.ensure_folder(ports.state.parent)
    tmp = ports.state.with_suffix(".tmp")
    ports.files.write_text(tmp, json.dumps(st, indent=1))
    ports.files.move_atomic(tmp, ports.state)
