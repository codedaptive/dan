from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from datetime import datetime
from functools import partial
from itertools import chain
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

from dan.manifest import reader
from dan.model.errors import HerdrError, Refused, TerminalError
from dan.model.team_name import team_name
from dan.model.team_session import team_session
from dan.policy.at_input import AT_INPUT
from dan.ports.scheduler import Screen
from dan.ports.session import ContinuePorts
from dan.seat.terminals_transport import TerminalsTransport

from .team_seats import team_seats


def log(ports: ContinuePorts, msg):
    ports.files.ensure_folder(ports.log.parent)
    ports.files.append(ports.log, f"{datetime.fromtimestamp(ports.clock.now()).strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")


def teams(ports: ContinuePorts):
    """team name -> team folder, for every manifest."""

    out = {}
    for m in ports.files.glob(ports.home / 'teams', '*.toml'):
        try:
            d = reader.loads(ports.files.read_text(m))
        except Exception:
            continue
        stem = ports.files.resolve(m).stem
        name = team_name(d.get("product"), stem)
        root = Path(ports.files.expanduser(reader.session_root(d, stem)))
        out[name] = root / "team"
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
    """The strict identity check before "continue" is typed into agent `name` of the team named `product`
    (SPEC-gortex-additions-2026-11-28, section 3): None when herdr's pid and birth token for the session equal the
    identity its team's state recorded, else "unknown owner: <pid>" ("?" when herdr reports none) and nothing may
    be typed. A session with no recorded identity is refused. No team or no managed session for the name (an
    external seat included): "unknown owner: ?", with no state or identity read. main.py stores the returned text
    as the entry's `unknown_owner`.
    Each manifest's team name (its product, else its file stem) is read alone, and only the matching one is built
    as a Team. A manifest that does not load is skipped: this runs from cron, and one bad manifest must not stop the sweep."""
    for manifest in sorted(ports.files.glob(ports.home / 'teams', '*.toml')):
        try:
            stem = ports.files.resolve(manifest).stem
            if team_name(reader.loads(ports.files.read_text(manifest)).get("product"), stem) != product:
                continue
            t = ports.open_team(str(manifest))
        except (SystemExit, Exception):
            continue
        s = t.managed(name)
        if s is None:
            break
        rec = t.load_state().get(s.key, {})
        return ports.identity_refused(SimpleNamespace(herdr=h, log=partial(log, ports), clock=t.ports.clock), s, dict(rec), "continue")
    log(ports, f"continue {name}: unknown owner: ?; no managed team session for this agent, so nothing sent")
    return "unknown owner: ?"


ERROR = "Connection lost mid-response"


MAX_PER_HOUR = 5


class IdleSeat(NamedTuple):
    """herdr_product: the team name the owner check needs for a seat in a herdr pane; None at a recorded address."""
    name: str
    turn: int | None
    read: Callable[[], str]
    prompt: Callable[[str], bool | None]
    screen: Screen
    herdr_product: str | None = None


def recorded_seats(ports: ContinuePorts, tmap: dict[str, Path],
                   seat_screen: Callable[[Mapping, str], Screen]) -> tuple[list[IdleSeat], dict[str, tuple]]:
    """The seats at their input box, at their recorded addresses, and for each team that is not stopped the team and
    the agent names that have a run record. Each team's terminals are opened by its own hc session. A manifest or team
    that does not load is left out, so one bad team does not stop the sweep; so is, with a log line, a team with an
    idle seat of unknown harness. When hc does not answer, its team has no live seats."""
    idle, recorded = [], {}
    for manifest in sorted(ports.files.glob(ports.home / 'teams', '*.toml')):
        try:
            product = team_name(reader.loads(ports.files.read_text(manifest)).get("product"), manifest.stem)
            if stopped(ports, tmap[product]):
                continue
            t = ports.open_team(str(manifest))
            st = t.load_state()
            record = ports.open_seat_record(t)
            terminals = ports.open_terminals(team_session(product))
            try:
                live, herdr = team_seats(terminals, record, t, st)
            except (TerminalError, OSError) as e:
                log(ports, f"hc: {product}: {e}")
                live, herdr = team_seats(None, record, t, st)
            with_record = {s.agent for s in t.sessions()} - {s.agent for s in herdr}
            transport = TerminalsTransport(terminals, record)
        except (SystemExit, Exception):
            continue
        try:
            seats = [IdleSeat(s.agent, turn, partial(terminals.read, address, lines=40),
                              partial(transport.deliver, s.agent), seat_screen(t.data.manifest, s.key))
                     for s, address, status, turn in live if status in AT_INPUT]
        except ValueError as e:
            log(ports, f"{product}: {e}")
            continue
        recorded[product] = t, with_record
        idle += seats
    return idle, recorded


def herdr_seat(ports: ContinuePorts, h, t, product: str, agent: dict,
               seat_screen: Callable[[Mapping, str], Screen]) -> IdleSeat | None:
    """The seat in agent's herdr pane, with the screen of the session that answers to its name; a name no session
    answers to gets its team's default screen. None, with a log line, when the harness is unknown."""
    name = agent["name"]
    s = t.managed(name)
    try:
        screen = seat_screen(t.data.manifest, s.key if s else name)
    except ValueError as e:
        log(ports, f"{name}: {e}")
        return None
    return IdleSeat(name, agent.get("completion_seq"), partial(h.agent_screen, name, lines=40),
                    partial(h.agent_prompt, name), screen, product)


def herdr_seats(ports: ContinuePorts, h, tmap: dict[str, Path], recorded: dict[str, tuple],
                seat_screen: Callable[[Mapping, str], Screen]) -> Iterator[IdleSeat]:
    """The seats at their input box in herdr panes of the teams in recorded, without those that have a run record. A
    name is matched against every team in tmap, so a pane of a team that is left out is never taken for a
    shorter-named team's."""
    try:
        agents = h.agents()
    except HerdrError as e:
        log(ports, f"herdr: {e}")
        return
    for a in agents:
        name = a.get("name") or ""
        product = next((p for p in sorted(tmap, key=len, reverse=True) if name.startswith(p + "-")), None)
        if a.get("agent_status") not in AT_INPUT or product not in recorded:
            continue
        t, with_record = recorded[product]
        if name not in with_record and (seat := herdr_seat(ports, h, t, product, a, seat_screen)):
            yield seat


def needs_continue(ports: ContinuePorts, seat: IdleSeat) -> bool:
    """A screen with no draft reader cannot show that the input box is empty, so its seat is never continued."""
    try:
        text = seat.read()
    except (HerdrError, TerminalError, OSError):
        return False
    if not any(ERROR in line for line in last_lines_above_box(ports, text)):
        return False
    return hasattr(seat.screen, "draft") and (seat.herdr_product is None or not seat.screen.draft(text))


def hourly_cap_reached(ports: ContinuePorts, h, name: str, rec: dict, now: float) -> bool:
    rec["times"] = [t for t in rec.get("times", []) if now - t < 3600]
    if len(rec["times"]) < MAX_PER_HOUR:
        return False
    if not rec.get("alerted"):
        rec["alerted"] = True
        h.notify(f"codeteam: {name} keeps losing its connection",
                 f"{MAX_PER_HOUR} 'continue' nudges in an hour; codeteam-continue has stopped nudging it.")
        log(ports, f"{name}: {MAX_PER_HOUR} nudges in an hour; stopped, Bob notified")
    return True


def nudge(ports: ContinuePorts, h, seat: IdleSeat, rec: dict, now: float) -> None:
    """Type "continue" to a seat whose ended turn lost its connection, and record it in rec, the seat's state entry."""
    name = seat.name
    if seat.turn is not None and rec.get("nudged_at_completion") == seat.turn:
        return
    if not needs_continue(ports, seat) or hourly_cap_reached(ports, h, name, rec, now):
        return
    if seat.herdr_product is not None and (owner := owner_refused(ports, h, seat.herdr_product, name)):
        rec["unknown_owner"] = owner
        return
    rec.pop("unknown_owner", None)
    try:
        started = seat.prompt("continue")
    except (HerdrError, Refused, TerminalError, OSError) as e:
        log(ports, f"{name}: prompt refused: {e}")
        return
    rec["alerted"] = False
    rec["times"].append(now)
    if started is False:
        log(ports, f"{name}: typed continue, but no turn started")
        return
    rec["nudged_at_completion"] = seat.turn
    log(ports, f"{name}: '{ERROR}' was its last output; typed continue")


def main(ports: ContinuePorts, seat_screen: Callable[[Mapping, str], Screen]):
    h = ports.open_panes(ports.session)
    tmap = teams(ports)
    idle, recorded = recorded_seats(ports, tmap, seat_screen)
    st = json.loads(ports.files.read_text(ports.state)) if ports.files.exists(ports.state) else {}
    now = ports.clock.now()
    for seat in chain(idle, herdr_seats(ports, h, tmap, recorded, seat_screen)):
        nudge(ports, h, seat, st.setdefault(seat.name, {"nudged_at_completion": None, "times": []}), now)
    ports.files.ensure_folder(ports.state.parent)
    tmp = ports.state.with_suffix(".tmp")
    ports.files.write_text(tmp, json.dumps(st, indent=1))
    ports.files.move_atomic(tmp, ports.state)
