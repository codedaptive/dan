"""Runtime.screen_hold: why nothing may be typed into a session now, from one read of its screen."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from .. import screen as screen_mod
from dan.model.errors import HerdrError
from ..store.real_mail import real_mail
from dan.model.team import Session
from .own_paste_enter import own_paste_enter


def screen_hold(self, s: Session, st, esc_ok=False, leave_view=False, own_paste="key"):
    """Why nothing may be typed into the session now, from one read of its screen, or None:
    "agent view" while its pane shows a subagent's view (a prompt would reach that agent, not the session:
    Coord-model-benchmarks, 2026-10-29), "typing" while someone has unsent text in its input box (Bob,
    2026-10-25: v1 never typed where the user types; v2 holds instead), except the loop's own unsent delivery
    (screen.own_paste against sent_text, which Runtime.deliver records): while no view is shown and the keyboard
    is not in the tasks list, that gets Enter once the identity check passes (own_paste_enter) and holds nothing,
    so the caller goes on to type its mail or /exit in the same call; a refused check or a failed Enter keeps the
    "typing" hold. own_paste says who sends that Enter (SPEC-v2-idle section 1.2): "key" (the tick, a forced
    stop; the strict identity_refused), "mail" (deliver; typing_refused) or None (a non-forced stop: no Enter,
    the "typing" hold stays). sent_text stays after the Enter; a read of an empty box clears it, and so does a
    draft that is not own_paste of it, where own_paste_enter runs. "task list" while no view is shown and the keyboard
    is in the background-tasks list, "exit dialog" while it shows Claude's "Background work is
    running" question after an /exit (screen.exit_dialog; herdr can show such a session working, so plan may
    never schedule confirm_exit): that read is answered by Runtime.confirm_exit when the session has a pending
    stop whose record holds an identity (otherwise the dialog is left for a person), and nothing else is read
    or recorded from it, neither a draft, a view nor the task list, and prompt_since, prompt_first_seen and
    prompt_pending stay as they were; "permission prompt" while it shows Claude Code's "Do you want to proceed?"
    question (screen.permission_prompt; its ❯ choice row is not a draft): prompt_since is set when the loop first
    sees it and restarted by Runtime.permission_no at each No not confirmed by the question going away,
    prompt_first_seen is set when the loop first sees it (or on the next read, for a record that has none) and no
    No restarts it (SPEC-permission-prompt-2026-11-30, section 1, point 2), Runtime.permission_no answers No once
    it has stood long enough and the identity check passes (identity_refused; a refusal sends no key and times it
    again), and
    no view or task list is read from that screen; its draft record (draft_since, draft_alerted) is cleared. A read
    of a screen that shows no such question (and no exit dialog) goes to Runtime.permission_no with no prompt, which
    clears prompt_since, prompt_first_seen and prompt_pending and sends no mail; an unreadable screen (None) calls
    nothing. With leave_view (deliver, which plan calls when herdr shows the session idle or done, or when
    main's own turn has ended: between_turns) a shown view also gets the next key of the walk back to
    `main` through the agent list (Runtime.leave_view, which stops at its key cap), and stays "agent view"
    until main's conversation shows; while its input box holds a draft the walk waits, sending no key,
    whatever typing_guard says. esc_ok sends Esc to take the keyboard out of the background-tasks list, only
    while no view is shown (in a view the keyboard in that list is the walk's). Each of the other holds is
    said once in the log per episode. Bob gets one herdr notification per episode, sent on the first call
    made once the hold has lasted draft_alert_min while real mail (not ride-along) is queued for the
    session; a hold with no such mail queued notifies nobody, and mail queued later in the same episode is
    notified then. The minutes in the notice are the hold's duration.
    typing_guard = false turns off only the "typing" hold and its notice: the draft is still read, and still
    stops the walk; the view check always runs. A screen that cannot be read (None) holds nothing: the mail is
    typed."""
    mail = []
    def mail_waits():
        # Looked up only when a notice is due, and once per call. Queued rows only: the notice says the
        # mail follows once main shows or the text is sent or cleared, and only queued mail does.
        # Held mail goes back to the queue on a status change, a completed turn or a loop start, not when
        # the hold ends. Ride-along rows are not real mail (plan skips them too): they start and wake
        # nothing, so they would not "follow".
        if not mail:
            mail.append(bool(real_mail(self.store.pending(s.key))))
        return mail[0]
    text = self.screen(s)
    if text and screen_mod.exit_dialog(text):
        # The dialog's rows are not a draft. Only a pending stop's dialog is answered (confirm_exit, when its record holds an
        # identity); one with no pending stop, or already answered, is left for a person (Stay would undo a forced stop's choice).
        rec = st.setdefault(s.key, {})
        if (rec.get("stopping_at") and not rec.get("exit_confirmed")
                or rec.get("dialog_checked") != rec.get("state_since")):
            try:
                self.confirm_exit(s, st)
            except HerdrError as e:
                self.log(f"confirm exit {s.display}: {e}")
        return "exit dialog"
    prompt = screen_mod.permission_prompt(text) if text is not None else None
    if prompt is not None:
        rec = st.setdefault(s.key, {})
        rec.update({"draft_since": None, "draft_alerted": False})
        if not rec.get("prompt_since"):
            rec["prompt_since"] = _pkg.ts()
            self.log(f"{s.display}: stopped at a permission prompt; holding its mail")
        if not rec.get("prompt_first_seen"):
            rec["prompt_first_seen"] = _pkg.ts()
        self.permission_no(s, st, prompt)
        return "permission prompt"
    if text is not None:
        self.permission_no(s, st, None)
    view = screen_mod.agent_view(text) if text else None
    listed = bool(text and screen_mod.task_list_focused(text) and not view)
    if listed and esc_ok:
        # The keyboard is in the background-tasks list (someone pressed ↓ past the box, or the list kept it on
        # `main` after the walk's enter: checked live, v2/RESULTS.md "Agent view walk-back keys"). A prompt
        # typed now is lost: Esc gives the keyboard back to the input box (callers pass esc_ok only when the
        # session's own turn has ended, so Esc interrupts nothing), and the mail goes on the next tick.
        rec = st.setdefault(s.key, {})
        try:
            self.herdr.agent_send_keys(s.agent, "esc")
            if not rec.get("tasklist_noted"):
                self.log(f"{s.display}: keyboard was in its background-tasks list; Esc back to the input box")
            rec["tasklist_noted"] = True
        except HerdrError as e:
            self.log(f"{s.display}: Esc out of its tasks list: {e}")
        return "task list"
    if not (text and screen_mod.task_list_focused(text)):
        st.setdefault(s.key, {})["tasklist_noted"] = False
    d = screen_mod.draft(text) if text else None
    typed = d if getattr(self.team, "typing_guard", True) else None
    rec = st.setdefault(s.key, {})
    if d == "":
        rec.pop("sent_text", None)
    alert_min = getattr(self.team, "draft_alert_min", 10)
    if not view:
        rec.update({"view_since": None, "view": None, "view_alerted": False, "view_left": False,
                    "walk_keys": 0, "walk_capped": False})
    else:
        if not rec.get("view_since"):
            rec["view_since"] = _pkg.ts()
            self.log(f"{s.display}: its pane shows {view}'s view, not its main conversation; holding its mail"
                     + (" until main shows" if leave_view else ""))
        rec["view"] = view
        if leave_view and not d:
            self.leave_view(s, text, st)
        mins = (_pkg.ts() - rec["view_since"]) / 60
        if mins >= alert_min and not rec.get("view_alerted") and mail_waits():
            rec["view_alerted"] = True
            self.herdr.notify(f"codeteam {self.team.product}: {s.display} shows {view}'s view",
                              f"Mail for {s.display} is waiting while its pane shows {view}'s view, not its main "
                              f"conversation ({int(mins)} min). Once its main conversation's turn has ended and "
                              f"its input box holds no unsent text, codeteam switches the pane back through its "
                              f"agent list; otherwise, go back to its main conversation and the mail follows.")
    # The draft is a person's unless it is the loop's own unsent delivery, sent here with Enter. Never in a view
    # (the Enter would reach that agent) nor with the keyboard in the tasks list (it would act on the list).
    if typed and not view and not listed and own_paste_enter(self, s, rec, typed, own_paste):
        typed = None
    if not typed:
        rec.update({"draft_since": None, "draft_alerted": False})
    else:
        if not rec.get("draft_since"):
            rec["draft_since"] = _pkg.ts()
            self.log(f"{s.display}: unsent text in its input box; holding its mail ({typed[:60]!r})")
        mins = (_pkg.ts() - rec["draft_since"]) / 60
        if mins >= alert_min and not rec.get("draft_alerted") and mail_waits():
            rec["draft_alerted"] = True
            self.herdr.notify(f"codeteam {self.team.product}: {s.display} has unsent text",
                              f"Mail for {s.display} is waiting while its input box holds text you have not sent "
                              f"({int(mins)} min). Send or clear it and the mail follows.")
    return "agent view" if view else "task list" if listed else "typing" if typed else None
