from dan.model.errors import HerdrError
from dan.model.scheduler import READY
from dan.model.team import Session
from dan.policy.real_mail import real_mail

from .own_paste_enter import own_paste_enter
from .recover_codex_enter import recover_codex_enter
from .runtime_seat_keys import exit_owed, seat_keys
from .runtime_stop import OWN_EXIT, retry_exit
from .screen_for_seat import screen_for_seat
from .trust_prompt_held import trust_prompt_held


def _exit_dialog(self, s, st, rec, explicit):
    if (rec.get("stopping_at") and not rec.get("exit_confirmed")
            or rec.get("dialog_checked") != rec.get("state_since")):
        try:
            self.confirm_exit(s, st, explicit)
        except HerdrError as e:
            self.log(f"confirm exit {s.display}: {e}")


def _permission(self, s, st, rec, prompt):
    rec.update({"draft_since": None, "draft_alerted": False})
    if not rec.get("prompt_since"):
        rec["prompt_since"] = self.clock.now()
        self.log(f"{s.display}: stopped at a permission prompt; holding its mail")
    if not rec.get("prompt_first_seen"):
        rec["prompt_first_seen"] = self.clock.now()
    self.permission_no(s, st, prompt)


def _escape_tasks(self, s, rec, explicit):
    try:
        if seat_keys(self, s, rec, "esc", explicit=explicit):
            if not rec.get("tasklist_noted"):
                self.log(f"{s.display}: keyboard was in its background-tasks list; Esc back to the input box")
            rec["tasklist_noted"] = True
    except HerdrError as e:
        self.log(f"{s.display}: Esc out of its tasks list: {e}")


def _view(self, s, st, rec, text, view, leave_view, draft, alert_min, mail_waits):
    if not view:
        rec.update({"view_since": None, "view": None, "view_alerted": False, "view_left": False,
                    "walk_keys": 0, "walk_capped": False})
        return
    if not rec.get("view_since"):
        rec["view_since"] = self.clock.now()
        self.log(f"{s.display}: its pane shows {view}'s view, not its main conversation; holding its mail"
                 + (" until main shows" if leave_view else ""))
    rec["view"] = view
    if leave_view and not draft:
        self.leave_view(s, text, st)
    mins = (self.clock.now() - rec["view_since"]) / 60
    if mins >= alert_min and not rec.get("view_alerted") and mail_waits():
        rec["view_alerted"] = True
        self.herdr.notify(f"codeteam {self.team.product}: {s.display} shows {view}'s view",
                          f"Mail for {s.display} is waiting while its pane shows {view}'s view, not its main "
                          f"conversation ({int(mins)} min). Once its main conversation's turn has ended and "
                          f"its input box holds no unsent text, codeteam switches the pane back through its "
                          f"agent list; otherwise, go back to its main conversation and the mail follows.")


def _draft(self, s, rec, typed, alert_min, mail_waits):
    if not typed:
        rec.update({"draft_since": None, "draft_alerted": False})
        return
    if not rec.get("draft_since"):
        rec["draft_since"] = self.clock.now()
        self.log(f"{s.display}: unsent text in its input box; holding its mail ({typed[:60]!r})")
    mins = (self.clock.now() - rec["draft_since"]) / 60
    if mins >= alert_min and not rec.get("draft_alerted") and mail_waits():
        rec["draft_alerted"] = True
        self.herdr.notify(f"codeteam {self.team.product}: {s.display} has unsent text",
                          f"Mail for {s.display} is waiting while its input box holds text you have not sent "
                          f"({int(mins)} min). Send or clear it and the mail follows.")


def _send_own_paste(self, s, rec, shown, draft, typed, own_paste, own_exit):
    """The draft still counted as unsent after any Enter sent to the loop's own text, and the hold that Enter leaves."""
    if own_exit:
        if own_paste == "mail":
            retry_exit(self, s, rec)
        return None, OWN_EXIT
    if shown and not draft and recover_codex_enter(self, s, rec, draft):
        return typed, "pending Enter resolved" if own_paste == "mail" else None
    pending = "enter_pending" in rec
    text = draft if pending else typed
    if not text or not own_paste_enter(self, s, rec, text, own_paste):
        return typed, None
    return None, "own paste entered" if pending and own_paste == "mail" else None


def _input_hold(self, s, st, rec, text, view, listed, leave_view, own_paste):
    mail = []

    def mail_waits():
        if not mail:
            mail.append(bool(real_mail(self.store.pending(s.key))))
        return mail[0]

    draft = screen_for_seat(self, s).draft(text) if text else None
    own_exit = exit_owed(self, s, rec, text)
    typed = draft if getattr(self.team, "typing_guard", True) and not own_exit else None
    if draft == "":
        rec.pop("sent_text", None)
    alert_min = getattr(self.team, "draft_alert_min", 10)
    _view(self, s, st, rec, text, view, leave_view, draft, alert_min, mail_waits)
    hold = "agent view" if view else "task list" if listed else None
    if not hold:
        typed, hold = _send_own_paste(self, s, rec, text, draft, typed, own_paste, own_exit)
        if typed:
            hold = "typing"
    _draft(self, s, rec, typed, alert_min, mail_waits)
    return hold


def screen_hold(self, s: Session, st, esc_ok=False, leave_view=False, own_paste="key") -> str | None:
    text = self.screen(s)
    rec = st.setdefault(s.key, {})
    if text is None:
        rec["prompt_since"] = None
        rec["tasklist_noted"] = False
        rec.pop("trust_noted", None)
        _input_hold(self, s, st, rec, text, None, False, leave_view, own_paste)
        return None if rec.get("status") in READY else "unreadable"
    if trust_prompt_held(self, s, rec, lambda: text):
        self.permission_no(s, st, None)
        return "trust prompt"
    screen = screen_for_seat(self, s)
    if text and screen.exit_dialog(text):
        self.permission_no(s, st, None)
        _exit_dialog(self, s, st, rec, own_paste == "asked")
        return "exit dialog"
    prompt = screen.permission_prompt(text)
    if prompt is not None:
        _permission(self, s, st, rec, prompt)
        return "permission prompt"
    self.permission_no(s, st, None)
    view = screen.agent_view(text) if text else None
    focused = text and screen.task_list_focused(text)
    listed = bool(focused and not view)
    if listed and esc_ok:
        _escape_tasks(self, s, rec, own_paste == "asked")
        return "task list"
    if not focused:
        rec["tasklist_noted"] = False
    return _input_hold(self, s, st, rec, text, view, listed, leave_view, own_paste)
