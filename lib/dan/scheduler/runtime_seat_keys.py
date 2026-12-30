"""Runtime.seat_keys and Runtime.draft_held, and the one owner of a seat start's pane refusals: their deadline and
seat fault (rec["pane_refusal"]), and the Enter a refusal left owed, tagged "exit" or "mail" (rec["pane_enter"])."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.errors import HerdrError, Refused
from dan.model.harness import Harness
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.team.record_seat_fault import record_seat_fault

from .codex_pane_transport import CodexPaneTransport
from .codex_seat import codex_seat
from .constants import STOP_RETRY_MAX_S, STOP_RETRY_S
from .orc_send import orc_send
from .screen_for_seat import screen_for_seat

if TYPE_CHECKING:
    from .runtime import Runtime


def pane_seat(rt: Runtime, key: str) -> bool:
    """True for a seat whose keys and typed lines go through its pane: Codex, AGY and Grok."""
    return rt.seat_harness(rt.team.data.manifest, key) in (Harness.CODEX, Harness.AGY, Harness.GROK)


def seat_keys(self: Runtime, s: Session, rec: dict, *keys: str, line: str | None = None,
              explicit: bool = False, tag: str | None = None) -> bool:
    """True when keys, or line submitted with Enter, were sent to s's seat.

    A Codex, AGY or Grok seat gets them through its pane. There, nothing is sent before the refusal deadline unless
    explicit says a person's request is being issued now, and a refusal returns False. tag names the Enter keys
    press, so a refused one stays owed to the pane it was meant for. A /exit whose Enter is already owed is not
    typed again: retry_exit decides its Enter. A new line is typed only where composer_takes allows it.
    Any other seat gets them by agent name, and herdr's errors reach the caller."""
    if not pane_seat(self, s.key):
        if line is None:
            self.herdr.agent_send_keys(s.agent, *keys)
        else:
            self.herdr.agent_prompt(s.agent, line)
        return True
    if line == "/exit" and exit_owed(self, s, rec, self.screen(s)):
        return self.retry_exit(s, rec)
    if not explicit and not pane_due(self, rec):
        return False
    if line is None:
        return _press(self, s, rec, keys, tag)
    return _submit(self, s, rec, line)


def draft_held(self: Runtime, s: Session, rec: dict) -> bool:
    """True when a pane seat's composer shows unsent text other than the /exit whose Enter is owed."""
    if not pane_seat(self, s.key):
        return False
    screen = self.screen(s)
    return not exit_owed(self, s, rec, screen) and bool(screen and screen_for_seat(self, s).draft(screen))


def owed_exit(rec: dict) -> dict | None:
    """The Enter owed to a typed /exit (pane, start, reason), whether or not it is still the pane's to take."""
    _adopt_exit_pending(rec)
    owed = rec.get("pane_enter")
    return owed if owed and owed["tag"] == "exit" else None


def clear_owed(rec: dict, tag: str | None) -> None:
    """Ends the owed Enter only when it is tag's."""
    owed = rec.get("pane_enter")
    if owed and owed["tag"] == tag:
        rec["pane_enter"] = None


def exit_owed(rt: Runtime, s: Session, rec: dict, screen: str | None) -> bool:
    """True while an Enter is owed to this start's typed /exit and the composer shows exactly /exit. Another start,
    or any other draft, the empty one included, ends it; a screen with no composer leaves the record and answers
    False."""
    owed = owed_exit(rec)
    if not owed:
        return False
    if owed["start"] == rec.get("starting_at"):
        draft = screen_for_seat(rt, s).draft(screen) if screen else None
        if draft in ("/exit", None):
            return draft == "/exit"
    clear_owed(rec, "exit")
    return False


def exit_unshown(rt: Runtime, s: Session, rec: dict) -> bool:
    """True while an AGY or Grok seat is owed an Enter on a /exit its screen did not show (asked after exit_owed):
    nothing is typed over it. A Codex seat's composer checks answer that for it."""
    return bool(owed_exit(rec)) and not codex_seat(rt, s.key)


def composer_takes(rt: Runtime, s: Session, rec: dict, pane: str | None) -> bool:
    """True when a pane seat's composer allows the send: with pane, Enter on the /exit it holds; without, typing a
    new line. Codex has its own composer checks. AGY and Grok are judged by the draft their parser shows: exactly
    /exit for the Enter; for a new line, an empty draft, and no /exit still owed."""
    screen = rt.screen(s)
    reader = screen_for_seat(rt, s)
    if codex_seat(rt, s.key):
        ready = CodexPaneTransport.exit_ready if pane else CodexPaneTransport.composer_ready
        return ready(reader, screen)
    draft = reader.draft(screen) if screen else None
    if pane:
        return draft == "/exit"
    return draft == "" and not owed_exit(rec)


def exit_refused(rt: Runtime, s: Session, rec: dict, reason: str, error: Exception) -> bool:
    """pane_refused for a /exit: its Enter stays owed when the text reached the pane."""
    owed = ({"tag": "exit", "pane": error.pane, "reason": reason}
            if isinstance(error, CodexPaneTransport.EnterRefused) else None)
    return pane_refused(rt, s, rec, "stop-refused", owed)


def _adopt_exit_pending(rec: dict) -> None:
    """Moves a live seat's earlier exit_pending record, with its unexpired deadline, into the two records above."""
    old = rec.pop("exit_pending", None)
    if not old or old["start"] != rec.get("starting_at"):
        return
    rec["pane_enter"] = {"tag": "exit", "pane": old["pane"], "start": old["start"], "reason": old["reason"]}
    if old["retry_at"]:
        delays = (rec.get("stop_refused") or {}).get("delays") or 1
        rec["pane_refusal"] = {"start": old["start"], "delays": delays, "filed": True, "retry_at": old["retry_at"]}


def _press(rt: Runtime, s: Session, rec: dict, keys: tuple, tag: str | None) -> bool:
    pane = None
    try:
        pane = current_pane(rt, s)
        owed = rec.get("pane_enter")
        if owed and owed["tag"] == tag and owed["start"] == rec.get("starting_at") and owed["pane"] != pane:
            return False
        rt.herdr.agent_send_keys(pane, *keys, by_pane=True)
    except (HerdrError, Refused) as e:
        owed = {"tag": tag, "pane": pane} if tag and pane else None
        _log_first(rt, s, e, pane_refused(rt, s, rec, "keys-refused", owed))
        return False
    pane_sent(rt, rec)
    clear_owed(rec, tag)
    return True


def _submit(rt: Runtime, s: Session, rec: dict, line: str) -> bool:
    if not composer_takes(rt, s, rec, None):
        return False
    try:
        CodexPaneTransport(herdr=rt.herdr, clock=rt.clock).deliver(s.agent, line)
    except (HerdrError, Refused) as e:
        first = (exit_refused(rt, s, rec, "asked", e) if line == "/exit"
                 else pane_refused(rt, s, rec, "keys-refused"))
        _log_first(rt, s, e, first)
        return False
    pane_sent(rt, rec)
    return True


def _log_first(rt: Runtime, s: Session, error: Exception, first: bool) -> None:
    if first:
        rt.log(f"keys {s.display}: {error}; not sent")


def current_pane(rt: Runtime, s: Session) -> str:
    workspace = rt.workspace(create=False)
    pane = workspace and rt.panes_by_label(workspace).get(s.agent)
    if not pane:
        raise HerdrError("agent_not_found")
    return pane["pane_id"]


def _episode(rec: dict) -> dict | None:
    _adopt_exit_pending(rec)
    episode = rec.get("pane_refusal")
    return episode if episode and episode["start"] == rec.get("starting_at") else None


def pane_retry_at(rec: dict) -> float:
    """The time before which nothing is sent to this start's pane on the loop's own account; 0 with no refusal."""
    episode = _episode(rec)
    return episode["retry_at"] if episode else 0


def pane_due(rt: Runtime, rec: dict) -> bool:
    return pane_retry_at(rec) <= rt.clock.now()


def pane_sent(rt: Runtime, rec: dict) -> None:
    """A send the pane took ends the episode, but not one sent ahead of its deadline."""
    if rec.get("pane_refusal") and pane_due(rt, rec):
        rec["pane_refusal"] = None


def pane_refused(rt: Runtime, s: Session, rec: dict, fault: str | None, owed: dict | None = None) -> bool:
    """Starts or extends this start's episode, keeps the Enter owed, and files fault unless the episode has filed
    one. True on the episode's first refusal."""
    episode = _episode(rec)
    delays = episode["delays"] + 1 if episode else 1
    filed = bool(episode and episode["filed"])
    rec["pane_refusal"] = {
        "start": rec.get("starting_at"), "delays": delays, "filed": filed or bool(fault),
        "retry_at": rt.clock.now() + min(STOP_RETRY_S * 2 ** (delays - 1), STOP_RETRY_MAX_S)}
    if owed:
        rec["pane_enter"] = {**owed, "start": rec.get("starting_at")}
    if fault and not filed:
        home = rt.ports.child_env().get("HOME")
        record_seat_fault(
            rt.files, rt.clock, fault_log_path(home) if home else None, reason=fault, folder=str(s.cwd),
            log=rt.log, who=s.display, orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"),
            send=orc_send(rt))
    return episode is None
