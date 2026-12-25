"""own_paste_enter: send the loop's own unsent paste with Enter, so it holds no mail and no stop."""
from dan.model.errors import HerdrError
from dan.model.team import Session
from dan.screen.own_paste import own_paste

from .identity_refused import identity_refused
from .typing_refused import typing_refused


def own_paste_enter(self, s: Session, rec: dict, d: str, enter: str | None) -> bool:
    """True when d, the unsent text in the session's input box, is the loop's own last delivery (own_paste against
    rec["sent_text"], which Runtime.deliver records) and Enter was sent to it, logged. sent_text is kept after the
    Enter, so a paste the Enter did not send gets Enter again on the next read; a d that is not own_paste of it is
    a person's text, and clears it. enter says who may send the Enter (SPEC-v2-idle section 1.2): "key" (the tick,
    a forced stop: no mail is typed, so the strict identity_refused checks the process), "mail" (deliver, which
    types mail next: typing_refused) or None (a non-forced stop: no key). False, with no key, when d is anyone
    else's text, enter is None or the identity check refuses; False, logged, when herdr fails the Enter. Called by
    screen_hold only while no agent view is shown (an Enter there would reach that agent) and the keyboard is not
    in the tasks list."""
    if not own_paste(d, rec.get("sent_text")):
        rec.pop("sent_text", None)
        return False
    if enter is None:
        return False
    check = identity_refused if enter == "key" else typing_refused
    if check(self, s, rec, "own paste"):
        return False
    try:
        self.herdr.agent_send_keys(s.agent, "enter")
    except HerdrError as e:
        self.log(f"own paste {s.display}: Enter failed ({e}); holding its mail")
        return False
    self.log(f"{s.display}: its input box held the loop's own unsent delivery ({d[:60]!r}); sent it with Enter")
    return True
