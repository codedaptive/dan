from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from types import SimpleNamespace
from typing import TYPE_CHECKING

from dan.model.errors import HerdrError, Refused, TerminalError
from dan.policy.at_input import AT_INPUT
from dan.ports.scheduler import Screen
from dan.seat.terminals_transport import TerminalsTransport

from .resources import Resources
from .team_seats import team_seats

if TYPE_CHECKING:
    from dan.model.team import Session


@dataclass(frozen=True)
class _Seat:
    session: Session
    address: str | None
    status: str
    read: Callable[[], str | None]
    send: Callable[[], object]
    unread: str = "screen unreadable"


class _HeldScreen(Screen):
    """Holds every pane: never an exit dialog, never the session's own input box, and no draft reader."""

    def exit_dialog(self, text: str) -> bool:
        return False

    def agent_view(self, text: str) -> str | None:
        return "held"


def screen_for_harness(claude: Screen, harness_of: Callable[[Mapping, str], str] | None,
                       manifest: Mapping, key: str) -> Screen:
    """claude's reader for a claude seat; any other harness is held, so nothing is typed into it. A harness_of of None
    is the manifest's own reader, imported here. An unknown harness value raises its ValueError."""
    if harness_of is None:
        from dan.manifest import harness_of as manifest_harness
        harness_of = manifest_harness.harness_of
    return claude if harness_of(manifest, key) == "claude" else _HeldScreen()


class TypeAll(Resources):
    seat_screen: Callable[[Mapping, str], Screen]

    def run(self, teams, command, *, wait, dry_run, idle_only) -> int:
        """Pass over the teams every 20 s until no seat is left to reach or `wait` minutes are up; a dry run makes one
        pass. Returns the exit code: 1 when a real run left or was refused a seat, else 0."""
        done, refused, shown = set(), {}, None
        deadline = self.ports.clock.now() + wait * 60
        while True:
            left = self.type_pass(teams, command, dry_run=dry_run, idle_only=idle_only, done=done, refused=refused)
            if dry_run or not left or self.ports.clock.now() >= deadline:
                break
            if left != shown:
                self._say(f"waiting on {len(left)} busy session(s): {', '.join(left)}")
                shown = left
            self.ports.clock.sleep(20)
        left += refused.values()
        self._say(f"done: {len(done)} session(s)" + (f"; not reached: {', '.join(left)}" if left else ""))
        return 1 if left and not dry_run else 0

    def type_pass(self, teams, command, *, dry_run, idle_only, done, refused) -> list[str]:
        """Try each seat not in done or refused once, adding to both; returns the entries of those still to reach."""
        left = []
        for t in teams:
            rt = self.Runtime(t, log=self._say)
            state = t.load_state()
            for seat in self._present(rt, t, state, command):
                key = (t.product, seat.session.key)
                if key in done or key in refused:
                    continue
                outcome, entry = self._attempt(rt, t, seat, state.get(seat.session.key, {}), dry_run, idle_only)
                if outcome == "done":
                    done.add(key)
                elif outcome == "refused":
                    refused[key] = entry
                elif outcome == "left":
                    left.append(entry)
        return left

    def _present(self, rt, t, state, command):
        """Yields a _Seat for each seat that is there: recorded ones through the terminals port, then those with no run
        record through herdr, whose address is None. A seat whose lookup failed comes last, with no screen to read and
        the error in unread."""
        record = self.seat_record(t)
        failed = []
        live, herdr = team_seats(rt.terminals, record, t, state, failed)
        transport = TerminalsTransport(rt.terminals, record)
        for s, address, status, _turn in live:
            yield _Seat(s, address, status, partial(self._read, rt.terminals.read, address),
                        partial(transport.deliver, s.agent, command))
        statuses = {}
        try:
            if herdr:
                statuses = {a.get("name"): a.get("agent_status", "unknown") for a in rt.herdr.agents()}
        except HerdrError as e:
            failed += [(s, str(e)) for s in herdr]
        for s in herdr:
            if s.agent in statuses:
                yield _Seat(s, None, statuses[s.agent], partial(self._read, rt.herdr.agent_screen, s.agent, lines=40),
                            partial(rt.herdr.agent_prompt, s.agent, command))
        for s, error in failed:
            yield _Seat(s, None, "unknown", lambda: None, lambda: None, f"lookup failed: {error}")

    def _read(self, screen, *args, **kwargs):
        """The text screen returns for the arguments, or None when it cannot be read; an empty screen is ""."""
        try:
            return screen(*args, **kwargs)
        except (HerdrError, TerminalError, OSError):
            return None

    def _attempt(self, rt, t, seat, rec, dry_run, idle_only):
        name = f"{t.product}/{seat.session.display}"
        text = seat.read()
        if text is None:
            return "left", f"{name} ({seat.unread})"
        try:
            screen = self.seat_screen(t.data.manifest, seat.session.key)
        except ValueError as e:
            return "left", f"{name} ({e})"
        if screen.exit_dialog(text):
            entry, final = self.answer_exit_dialog(rt, t, seat.session, rec, dry_run, seat.address)
            return "refused" if final else "left", entry
        if not self._ready(rt, seat, rec, idle_only) or self._screen_holds(screen, seat, text):
            return "left", f"{name} ({seat.status})"
        return self._type(rt, seat, rec, name, dry_run)

    def _ready(self, rt, seat, rec, idle_only):
        return seat.status in AT_INPUT or (not idle_only and seat.status == "working" and rt.between_turns(
            seat.session.key, dict(rec), self.ports.clock.now()))

    def _screen_holds(self, screen, seat, text):
        return screen.agent_view(text) or (seat.address is None and screen.draft(text))

    def _type(self, rt, seat, rec, name, dry_run):
        owner = None
        if seat.address is None:
            checker = SimpleNamespace(herdr=rt.herdr, clock=rt.clock, log=lambda _line: None) if dry_run else rt
            owner = self.identity_refused(checker, seat.session, dict(rec), "type-all")
        if dry_run:
            self._say(f"would not type into {name}: {owner}" if owner else f"would type into {name}")
            return "skipped" if owner else "done", None
        if owner:
            return "refused", f"{name} (refused: {owner})"
        try:
            seat.send()
        except Refused as e:
            return "refused", f"{name} (refused: {e})"
        except (HerdrError, TerminalError, OSError) as e:
            return "left", f"{name} (refused: {e})"
        self._say(f"typed into {name}")
        return "done", None

    def _say(self, line):
        print(line, file=self.ports.stdout())

    def answer_exit_dialog(self, rt, t, s, rec, dry_run, address=None):
        """Esc (Stay, the key the loop's _close_on sends to cancel an exit); nothing while the loop's record shows a
        stop still pending, or a forced stop (stop_reason "asked") it has answered or left for a person. A recorded seat
        gets Terminals.interrupt at its address and no identity check. A seat in a herdr pane (address None) first goes
        through the loop's identity check (identity_refused) on a copy of rec: a session whose herdr pid and birth do
        not equal its recorded identity, or that has none, gets no key. Returns (the session's entry for the list of
        those not reached, True when that entry is an identity refusal, final for this run)."""
        name = f"{t.product}/{s.display}"
        if rec.get("stopping_at") and (not rec.get("exit_confirmed") or rec.get("stop_reason") == "asked"):
            return f"{name} (exit dialog: left to the loop)", False
        if dry_run:
            self._say(f"would press Esc on {name}'s exit dialog")
            return f"{name} (exit dialog)", False
        if address is None and (owner := self.identity_refused(rt, s, dict(rec), "type-all Esc")):
            return f"{name} (refused: {owner})", True
        outcome = "stopped"
        try:
            if address is None:
                rt.herdr.agent_send_keys(s.agent, "esc")
            else:
                outcome = rt.terminals.interrupt(address)
        except (HerdrError, TerminalError, OSError) as e:
            return f"{name} (refused: {e})", False
        self._say(f"pressed Esc (Stay) on {name}'s exit dialog" if outcome == "stopped"
                  else f"interrupt on {name}'s exit dialog: {outcome}")
        return f"{name} (exit dialog)", False

    def team_list(self, names):
        out = []
        for m in sorted(self.ports.files.glob(self.HOME / "teams", "*.toml")):
            if names and m.stem not in names:
                continue
            try:
                t = self.Team(str(m))
            except SystemExit:
                continue
            if not self.ports.files.exists(t.dir / "up") or self.ports.files.exists(t.dir / "down") or t.halted():
                continue
            out.append(t)
        return out
