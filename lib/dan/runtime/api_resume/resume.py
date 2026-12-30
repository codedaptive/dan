from __future__ import annotations

from dan.paths.program_name import program_name
from dan.runtime.output import Output
from dan.runtime.records import Records
from dan.runtime.registry import Registry
from dan.runtime.typing_panes import TypingPanes

import json
from datetime import datetime
from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.settings import API_RESUME_LINE
from dan.timefmt.epoch import iso_epoch


def api_error_stall(ports: RuntimePorts, transcript, tail_bytes=262144):
    """(error, epoch) when the transcript's last user/assistant entry is an API error, else None."""
    for line in reversed(ports.read_tail(transcript, tail_bytes) or []):
        if '"type":"user"' not in line and '"type":"assistant"' not in line \
                and '"type": "user"' not in line and '"type": "assistant"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") not in ("user", "assistant"):
            continue
        if d.get("type") == "assistant" and d.get("isApiErrorMessage"):
            ts = d.get("timestamp", "")
            try:
                when = iso_epoch(ts, expand_z=True)
            except ValueError:
                when = ports.clock.now()
            return (d.get("error") or "api error", when)
        return None
    return None


def resume_api_stalled(session: Session, t, team, reg, now=None, dry_run=False):
    ports = session.ports
    now = now or ports.clock.now()
    statef = Registry.registry_file(t).parent / "api-resume.json"
    st = Records.load_json(session, statef, {})
    due = []
    for n, e in reg.items():
        if n not in team["lanes"] and n not in t.staff():
            continue
        if e.get("state") != "awake" or not Registry._rt(session).alive(e.get("pid")) or not e.get("transcript"):
            continue
        stall = api_error_stall(ports, e["transcript"])
        rec = st.get(n, {})
        if not stall:
            st.pop(n, None)
            continue
        err, when = stall
        if rec.get("err_at") != when:
            rec = {"err_at": when, "attempts": 0, "last_try": 0}
        wait = min(60, 5 * 2 ** rec["attempts"]) * 60
        if now - max(when, rec["last_try"]) >= wait:
            due.append((when, n, err, rec))
        st[n] = rec
    for when, n, err, rec in sorted(due)[:ports.resume_limit]:
        if TypingPanes.typed_off(t, n):
            if not rec.get("told"):
                Output.say_line(session, f"{t.display(n)}: stalled on an API error ({err}) since "
                         f"{datetime.fromtimestamp(when):%H:%M}; {program_name('codeteam')} never types into it, so it waits for you")
                rec["told"] = True
            continue
        if dry_run:
            Output.say_line(session, f"{t.display(n)}: would resume after an API error ({err})")
            continue
        if TypingPanes.type_checked(session, t, team, n, reg[n], API_RESUME_LINE.format(err=err), stop=False):
            rec.update({"attempts": rec["attempts"] + 1, "last_try": now})
            Output.say_line(session, f"{t.display(n)}: resumed after an API error ({err}), try {rec['attempts']}")
    if not dry_run:
        Records.save_json(session, statef, st)


def cmd_compact_now(session: Session, t, args):
    """Run by the zone guard's Stop hook once a session has written its handoff
    (/prepare-for-compact ends with "Ready. Run /compact now."): type /compact into
    its tab through type_checked, wait until the compaction lands in its transcript, then type the line
    that has it recover and carry on. A session never compacts itself, and an
    automatic compaction at 100% would cut it off with no handoff."""
    ports = session.ports
    team = Records.load_team(session, t)
    n = args.session
    e = Records.load_json(session, Registry.registry_file(t), {}).get(n, {})
    tr = Path(args.transcript) if args.transcript else None

    def boundaries():
        try:
            return ports.files.read_text(tr, errors='ignore').count('"compact_boundary"') if tr else 0
        except OSError:
            return 0
    ports.clock.sleep(3)
    before = boundaries()
    if not TypingPanes.type_checked(session, t, team, n, e, "/compact", stop=False):
        Output.say_line(session, f"{n}: compact-now could not type into its tab")
        return
    Output.say_line(session, f"{n}: /compact after its handoff")
    end = ports.clock.now() + 1200
    while ports.clock.now() < end:
        ports.clock.sleep(10)
        if boundaries() > before:
            break
    else:
        Output.say_line(session, f"{n}: no compaction seen in 20 min; resume line not typed")
        return
    ports.clock.sleep(5)
    if TypingPanes.type_checked(session, t, team, n, e, "Compaction done. Follow `Cold-start recovery` in your role "
                         "file before you act on any mail. Only if MOOT recall is incomplete or fails, "
                         "use an authorized previous local transcript of this same team and seat, if one exists. Then "
                         f"carry on with your work: run `{t.cmd('watch')} {n} --now` and do what it prints.",
                         stop=False):
        Output.say_line(session, f"{n}: resumed after /compact")
