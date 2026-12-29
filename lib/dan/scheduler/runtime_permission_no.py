"""Runtime.permission_no: the No to a permission question that has stood too long
(SPEC-permission-prompt-2026-11-30, section 1)."""
import re

from dan.manifest.seats import seat_name
from dan.model.errors import TerminalError
from dan.model.team import Session

from .recorded_address import recorded_address
from .screen_for_seat import screen_for_seat

PERMISSION_NO_S = 120
REFUSED = ("codeteam refused a command that stopped at a permission prompt; write the steps into a script file "
           "and run it, no rm inside bash -c, heredocs, make -f - or quoted traps")


def permission_no(self, s: Session, st, prompt: dict | None):
    """Answers No (prompt["no"], the No row's digit; never Yes, which could run a command nobody checked) once
    the question has stood PERMISSION_NO_S since prompt_since. The mail (REFUSED to the session, a line naming the
    session and the command to the orchestrator) goes on each No confirmed in the same call (_confirm_no). A No
    confirmed by the question going away clears prompt_since and prompt_first_seen, so a question asked after it
    is timed from when screen_hold first sees it; one confirmed by the Enter restarts prompt_since: a question still
    shown PERMISSION_NO_S after it gets the No again, since the agent may have asked again
    (SPEC-permission-prompt-2026-11-30, section 1, point 3). The digit and the Enter
    go to the session's recorded terminal address. Any other outcome (the terminal reports the digit, the follow-up
    read or the Enter as failed, or the read shows the cursor on another row) is unconfirmed: logged, no mail,
    prompt_pending set, and prompt_since restarted.
    prompt_first_seen (the start of the duration status shows) is never restarted by a No: only a read that shows
    no question clears it (SPEC-permission-prompt-2026-11-30, section 1, point 2).
    prompt None is a readable screen with no question: prompt_since, prompt_first_seen and prompt_pending clear,
    and an unconfirmed No is logged once as unknown (a person at the pane may have answered it), with no mail."""
    rec = st.setdefault(s.key, {})
    if prompt is None:
        if rec.get("prompt_pending"):
            self.log(f"permission prompt {s.display}: the question went away after an unconfirmed No; "
                     "how it was answered is unknown (a person at the pane may have answered it)")
        rec.update({"prompt_since": None, "prompt_pending": None, "prompt_first_seen": None})
        return
    if self.clock.now() - rec["prompt_since"] < PERMISSION_NO_S:
        return
    address = recorded_address(rec)
    try:
        self.terminals.keys(address, [prompt["no"]])
        confirmed = _confirm_no(self, s, address, prompt["no"])
        why = "the No did not show on its screen"
    except TerminalError as e:
        confirmed, why = None, str(e)
    if not confirmed:
        rec.update({"prompt_pending": True, "prompt_since": self.clock.now()})
        self.log(f"permission prompt {s.display}: No unconfirmed ({why}); tried again in "
                 f"{PERMISSION_NO_S // 60} min if the question still stands")
        return
    if confirmed == "gone":
        rec.update({"prompt_pending": None, "prompt_since": None, "prompt_first_seen": None})
    else:
        rec.update({"prompt_pending": None, "prompt_since": self.clock.now()})
    cmd = prompt["command"] or "could not be read from its screen"
    self.log(f"{s.display}: answered No to a permission prompt (command: {cmd})")
    self.store.add("general", "codeteam", "NOTE", s.display, s.key, REFUSED)
    self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                   f"{s.display} stopped at a permission prompt; codeteam answered No. Command: {cmd}")


def _confirm_no(self, s: Session, address: str, no: str) -> str | None:
    """How the No is confirmed, from one read after the digit, or None when it is not. A digit either closes the
    dialog on its row or moves the cursor (❯, or › on Codex) to it. The question gone is "gone" (a stale read could
    only show it still up); still shown with its cursor on the No row (read from the choice rows below its last
    question line, so a cursor line above the dialog does not count) gets Enter and is "enter" once the Enter is sent;
    any other row is None and gets nothing. Never Esc: a read just after the digit can be stale, and an Esc into a
    running turn would interrupt it. A Codex seat's whole screen is read, since its command can push the question
    above the last 20 lines. A TerminalError from the read or the Enter is raised to the caller."""
    screen, codex = screen_for_seat(self, s)
    question, cursor = (codex.QUESTION, codex.CURSOR) if codex else (self.ports.question, "❯")
    text = self.terminals.read(address, lines=0 if codex else 20)
    if screen.permission_prompt(text) is None:
        return "gone"
    rows = text.rpartition(question)[2].splitlines()
    if not any(re.match(rf"[\s│]*{cursor}\s*{no}\.", screen.plain(t)) for t in rows):
        return None
    self.terminals.keys(address, ["enter"])
    return "enter"
