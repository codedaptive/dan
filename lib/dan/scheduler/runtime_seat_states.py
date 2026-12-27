"""Runtime.seat_states: each seat's state, from the events of the terminal its record names."""
from typing import NamedTuple

from .end_run import end_run
from .recorded_address import recorded_address
from .seat_status import seat_status


class _Run(NamedTuple):
    status: str = "unknown"
    seq: int | None = None
    turn: int = 0
    ended: bool = False
    exit_code: int | None = None
    lost: bool = False


def _after(run: _Run, event) -> _Run:
    if event.type == "status" and event.status is not None:
        return run._replace(status=seat_status(event.status), seq=event.seq)
    if event.type == "turn" and event.state is not None:
        return run._replace(turn=event.turn)
    if event.type in ("finished", "lost"):
        return run._replace(ended=True, exit_code=event.exit_code, lost=event.type == "lost")
    return run


def _apply_events(rt, st: dict, events: list) -> None:
    runs = rt.seat_runs
    recorded = {rec.get("address") for rec in st.values() if isinstance(rec, dict)}
    for event in events:
        if event.type == "missed" or event.type in ("created", "labels") and event.terminal not in recorded:
            rt.seats_stale = True
        if event.terminal is not None:
            runs[event.terminal] = _after(runs.get(event.terminal, _Run()), event)


def _listed(runs: dict[str, _Run], terminals) -> dict[str, _Run]:
    ended = {address: run for address, run in runs.items() if run.ended}
    live = {t.address: runs.get(t.address, _Run())._replace(status=seat_status(t.status), turn=t.turn)
            for t in terminals}
    return live | ended


def seat_states(self, st: dict, now: float, events: list) -> dict[str, tuple]:
    """{key: (status, address, seq, turn, address)} for the team's seats. seq is the last status event's; turn counts
    the turns the recorded run has ended. A seat with no live recorded run is ("absent", its last address, None, None,
    its last address); a run found ended now gets its end in st and still gives its turn count. The terminals are
    listed when the stream is new or missed events, or when a terminal no record names is created or labelled: a
    recorded run that list does not name has ended, and report_strays gets the list. With no terminals every seat
    is absent, with no address, and no end is recorded."""
    self.obs_at = self.clock.monotonic()
    if self.terminals is None:
        return {s.key: ("absent", None, None, None, None) for s in self.team.sessions()}
    _apply_events(self, st, events)
    runs = self.seat_runs
    gone = _Run()
    if self.seats_stale:
        listed = self.terminals.list(labels={"dan.team": self.team.product})
        self.report_strays(st, listed)
        runs = self.seat_runs = _listed(runs, listed)
        self.seats_stale, gone = False, _Run(ended=True, lost=True)
    out = {}
    for s in self.team.sessions():
        rec = st.get(s.key, {})
        address = recorded_address(rec)
        if address is None:
            out[s.key] = ("absent", rec.get("address"), None, None, rec.get("address"))
            continue
        run = runs.setdefault(address, gone)
        if run.ended:
            end_run(self, s, rec, now, run.exit_code, "lost" if run.lost else None)
        out[s.key] = ("absent" if run.ended else run.status, address, run.seq, run.turn, address)
    return out
