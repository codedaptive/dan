"""Runtime.check_api_error: a turn that ended on an API error, reported once."""
from .. import screen as screen_mod


def check_api_error(self, key, rec):
    """A turn that ended on an API error (with Claude Code's own retries spent): tell Bob and leave a
    note for the orchestrator's next prompt, once per episode. The session is otherwise idle and
    takes mail as usual."""
    s = self.team.session(key) if hasattr(self.team, "session") else None
    if not s:
        return
    text = self.screen(s)
    err = screen_mod.api_error(text) if text else None
    if not err or rec.get("api_error") == err:
        return
    rec["api_error"] = err
    msg = f"{s.display}'s last turn ended on an API error: {err}"
    self.log(msg)
    self.herdr.notify(f"codeteam {self.team.product}: {s.display} hit an API error", err)
    if key != "orc":
        self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc",
                       msg + ". It takes mail as usual; codeteam reports this only once.", ride=True)
