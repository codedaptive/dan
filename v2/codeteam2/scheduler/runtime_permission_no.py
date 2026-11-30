"""Runtime.permission_no: the No to a permission question that has stood too long
(SPEC-permission-prompt-2026-11-30, section 1)."""
import re

# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..herdr import HerdrError
from ..screen import permission_prompt, plain
from ..screen.permission_prompt import QUESTION
from ..team import Session
from .identity_refused import identity_refused

# The spec's 2 minutes from when the loop first saw the question: long enough for a person at the pane to answer
# it first, short enough that a session does not sit stopped for hours (Coord-tooling sat 11 h).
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
    (SPEC-permission-prompt-2026-11-30, section 1, point 3). The digit and the Enter are
    each typed only when the identity check passes right before it (identity_refused, with no exception for a
    session from before identities were recorded; point 6). A refused digit sends no key and no mail, leaves
    prompt_pending as it was, and restarts prompt_since. Any other outcome (herdr reports the digit, the follow-up
    read or the Enter as failed, the read shows the ❯ on another row, or the Enter is refused by the identity
    check) is unconfirmed: logged, no mail, prompt_pending set, and prompt_since restarted.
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
    if _pkg.ts() - rec["prompt_since"] < PERMISSION_NO_S:
        return
    if identity_refused(self, s, rec, what="permission prompt"):
        rec["prompt_since"] = _pkg.ts()
        return
    try:
        self.herdr.agent_send_keys(s.agent, prompt["no"])
        confirmed = _confirm_no(self, s, rec, prompt["no"])
        why = "the No did not show on its screen, or its Enter was refused"
    except HerdrError as e:
        confirmed, why = None, str(e)
    if not confirmed:
        rec.update({"prompt_pending": True, "prompt_since": _pkg.ts()})
        self.log(f"permission prompt {s.display}: No unconfirmed ({why}); tried again in "
                 f"{PERMISSION_NO_S // 60} min if the question still stands")
        return
    if confirmed == "gone":
        rec.update({"prompt_pending": None, "prompt_since": None, "prompt_first_seen": None})
    else:
        rec.update({"prompt_pending": None, "prompt_since": _pkg.ts()})
    cmd = prompt["command"] or "could not be read from its screen"
    self.log(f"{s.display}: answered No to a permission prompt (command: {cmd})")
    self.store.add("general", "codeteam", "NOTE", s.display, s.key, REFUSED)
    self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc",
                   f"{s.display} stopped at a permission prompt; codeteam answered No. Command: {cmd}")


def _confirm_no(self, s: Session, rec: dict, no: str) -> str | None:
    """How the No is confirmed, from one read after the digit, or None when it is not. A digit either closes the
    dialog on its row or moves the ❯ to it. The question gone is "gone" (a stale read could only show it still up);
    still shown with its ❯ on the No row (read from the choice rows below its last question line, so a ❯ line above
    the dialog does not count) gets Enter and is "enter" once the Enter is sent, when identity_refused passes again
    right before it (refused: no Enter, None); any other row is None and gets nothing. Never Esc:
    a read just after the digit can be stale, and an Esc into a running turn would interrupt it. A HerdrError
    from the read or the Enter is raised to the caller."""
    lines = [plain(t).strip().strip("│").strip() for t in self.herdr.agent_read(s.agent, lines=20).splitlines()]
    if permission_prompt("\n".join(lines)) is None:
        return "gone"
    asked = max(i for i, t in enumerate(lines) if t == QUESTION)
    if not any(re.match(rf"❯\s*{no}\.", t) for t in lines[asked + 1:]):
        return None
    if identity_refused(self, s, rec, what="permission prompt"):
        return None
    self.herdr.agent_send_keys(s.agent, "enter")
    return "enter"
