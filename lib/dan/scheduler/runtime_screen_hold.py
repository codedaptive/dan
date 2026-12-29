"""Runtime.screen_hold: why nothing may be typed into a session now, from one read of its screen."""
from dan.model.errors import TerminalError
from dan.model.team import Session
from dan.policy.real_mail import real_mail
from dan.ports.scheduler import Screen

from .recorded_address import recorded_address
from .screen_for_seat import screen_for_seat


def screen_hold(self, s: Session, st: dict, esc_ok: bool = False, leave_view: bool = False) -> str | None:
    """Why nothing may be typed into the session now, from one read of its recorded terminal, or None. A screen
    that cannot be read holds nothing.
    "exit dialog": Claude's "Background work is running" question after an /exit. Runtime.confirm_exit answers it
    for a pending stop; otherwise it is left for a person. Nothing else is read or recorded from that screen.
    "permission prompt": Claude Code's "Do you want to proceed?" question. prompt_since and prompt_first_seen are
    set when it is first seen, and Runtime.permission_no answers No once it has stood long enough. Any other
    readable screen goes to Runtime.permission_no with no prompt, which clears that record.
    "agent view": the terminal shows a subagent's view, where a prompt would reach that agent. With leave_view each
    call also sends the next key of the walk back to `main` (Runtime.leave_view). Bob gets one herdr notification
    per episode, once it has lasted draft_alert_min while real mail (not ride-along) is queued.
    "task list": the keyboard is in the background-tasks list while no view is shown. esc_ok sends Esc to give it
    back to the input box; callers set it only when the session's own turn has ended.
    "unknown screen": a Codex seat shows a readable screen its readers do not recognise. A trust prompt among these
    is logged once per episode and never gets a key."""
    rec = st.setdefault(s.key, {})
    try:
        screen, codex = screen_for_seat(self, s)
    except ValueError as e:
        self.log(f"{s.display}: {e}; holding its mail")
        return "invalid harness"
    text = self.screen(s, rec)
    if text is not None:
        if codex:
            _note_trust_prompt(self, s, rec, codex.trust_prompt(text))
        if text and screen.exit_dialog(text):
            _exit_dialog(self, s, st, rec, text)
            return "exit dialog"
        prompt = screen.permission_prompt(text)
        if prompt is not None:
            _permission_prompt(self, s, st, rec, prompt)
            return "permission prompt"
        self.permission_no(s, st, None)
        if codex and not codex.known(text):
            return "unknown screen"
    return _view_hold(self, s, st, rec, screen, text, esc_ok, leave_view)


def _view_hold(self, s: Session, st: dict, rec: dict, screen: Screen, text: str | None, esc_ok: bool,
               leave_view: bool) -> str | None:
    view = screen.agent_view(text) if text else None
    focused = bool(text and screen.task_list_focused(text))
    if not focused:
        rec["tasklist_noted"] = False
    if view:
        _agent_view(self, s, st, rec, text, view, leave_view)
        return "agent view"
    if focused and esc_ok:
        _leave_task_list(self, s, rec)
        return "task list"
    rec.update({"view_since": None, "view": None, "view_alerted": False, "view_left": False,
                "walk_keys": 0, "walk_capped": False})
    return "task list" if focused else None


def _note_trust_prompt(self, s: Session, rec: dict, shown: bool) -> None:
    if shown and not rec.get("trust_noted"):
        self.log(f"codex-trust-prompt {s.display}: its pane asks for trust, which is never answered with a key; "
                 "holding its mail")
    rec["trust_noted"] = shown


def _exit_dialog(self, s: Session, st: dict, rec: dict, text: str) -> None:
    if (rec.get("stopping_at") and not rec.get("exit_confirmed")
            or rec.get("dialog_checked") != rec.get("state_since")):
        try:
            self.confirm_exit(s, st, text)
        except TerminalError as e:
            self.log(f"confirm exit {s.display}: {e}")


def _permission_prompt(self, s: Session, st: dict, rec: dict, prompt: dict) -> None:
    if not rec.get("prompt_since"):
        rec["prompt_since"] = self.clock.now()
        self.log(f"{s.display}: stopped at a permission prompt; holding its mail")
    if not rec.get("prompt_first_seen"):
        rec["prompt_first_seen"] = self.clock.now()
    self.permission_no(s, st, prompt)


def _leave_task_list(self, s: Session, rec: dict) -> None:
    try:
        self.terminals.keys(recorded_address(rec), ["esc"])
    except TerminalError as e:
        self.log(f"{s.display}: Esc out of its tasks list: {e}")
        return
    if not rec.get("tasklist_noted"):
        self.log(f"{s.display}: keyboard was in its background-tasks list; Esc back to the input box")
    rec["tasklist_noted"] = True


def _agent_view(self, s: Session, st: dict, rec: dict, text: str, view: str, leave_view: bool) -> None:
    if not rec.get("view_since"):
        rec["view_since"] = self.clock.now()
        self.log(f"{s.display}: its pane shows {view}'s view, not its main conversation; holding its mail"
                 + (" until main shows" if leave_view else ""))
    rec["view"] = view
    if leave_view:
        self.leave_view(s, text, st)
    mins = (self.clock.now() - rec["view_since"]) / 60
    if (mins >= getattr(self.team, "draft_alert_min", 10) and not rec.get("view_alerted")
            and real_mail(self.store.pending(s.key))):
        rec["view_alerted"] = True
        self.herdr.notify(f"codeteam {self.team.product}: {s.display} shows {view}'s view",
                          f"Mail for {s.display} is waiting while its pane shows {view}'s view, not its main "
                          f"conversation ({int(mins)} min). Once its main conversation's turn has ended, codeteam "
                          f"switches the pane back through its agent list; otherwise, go back to its main "
                          f"conversation and the mail follows.")
