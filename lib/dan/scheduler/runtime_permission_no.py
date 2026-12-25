from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.errors import HerdrError
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED
from dan.policy.permission_wait import PERMISSION_NO_S

from .identity_refused import identity_refused
from .screen_for_seat import screen_for_seat

REFUSED = ("codeteam refused a command that stopped at a permission prompt; write the steps into a script file "
           "and run it, no rm inside bash -c, heredocs, make -f - or quoted traps")


def permission_no(self, s: Session, st, prompt: dict | None) -> None:
    rec = st.setdefault(s.key, {})
    if prompt is None:
        if rec.get("prompt_pending"):
            self.log(f"permission prompt {s.display}: the question went away after an unconfirmed No; "
                     "how it was answered is unknown (a person at the pane may have answered it)")
        rec.update({"prompt_since": None, "prompt_pending": None, "prompt_first_seen": None})
        return
    if prompt["no"] is None or self.clock.now() - rec["prompt_since"] < PERMISSION_NO_S:
        return
    if identity_refused(self, s, rec, what="permission prompt"):
        rec["prompt_since"] = self.clock.now()
        return
    try:
        self.herdr.agent_send_keys(s.agent, prompt["no"])
        confirmed = _confirm_no(self, s, rec, prompt["no"])
        why = "the No did not show on its screen, or its Enter was refused"
    except HerdrError as e:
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
    self.store.add("general", NEW_STORED.sender, "NOTE", s.display, s.key, REFUSED)
    self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                   f"{s.display} stopped at a permission prompt; codeteam answered No. Command: {cmd}")


def _confirm_no(self, s: Session, rec: dict, no: str) -> str | None:
    prompt = screen_for_seat(self, s).permission_prompt(self.herdr.agent_screen(s.agent, lines=20))
    if prompt is None:
        return "gone"
    if prompt["selected"] != no or prompt["no"] != no:
        return None
    if identity_refused(self, s, rec, what="permission prompt"):
        return None
    self.herdr.agent_send_keys(s.agent, "enter")
    return "enter"
