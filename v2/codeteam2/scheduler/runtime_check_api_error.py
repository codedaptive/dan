"""Runtime.check_api_error: a turn that ended on an API error opens a stall, reported once
(SPEC-api-retry-wait-2026-12-02 §3)."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from .. import screen as screen_mod
from .ended_on_api_error import ended_on_api_error
from .last_request_model import last_request_model
from .model_family import model_family


def check_api_error(self, key, rec):
    """Called by tick when a working session's turn ends. A turn ended on an API error when its pane shows an API
    error line and its transcript's last answer is Claude Code's API error record (ended_on_api_error, §3.1): a pane
    that only quotes "API Error" after a healthy answer is nothing. Such a turn opens the stall, rec["api_stall"],
    with the family of the model its last api-request named; runtime_api_stall resumes and ends it. The stall is
    reported once: logged, a herdr notice to Bob, and a NOTE for the orchestrator's next prompt (none about the
    orchestrator itself). A turn that ends on an API error again while the stall is open after its resume line gets
    one NOTE that the resume did not take, and nothing more. Nothing is done while an API retry episode the loop sent
    its Esc to is open: a turn the loop interrupted is not one that ended on an error (§2.6). An episode with no Esc
    does not stop the check: a wait Claude Code ends with an error by itself is a turn that ended on one (§3).
    The session otherwise takes mail as usual."""
    if (rec.get("api_retry") or {}).get("esc_at") is not None:
        return
    s = self.team.session(key) if hasattr(self.team, "session") else None
    if not s:
        return
    text = self.screen(s)
    err = screen_mod.api_error(text) if text else None
    if not err:
        return
    path = self.transcript(rec)
    if not (path and ended_on_api_error(path)):
        return
    stall = rec.get("api_stall")
    if stall is None:
        rec["api_stall"] = {"since": _pkg.ts(), "line": err, "resumed": False, "failed_noted": False,
                            "family": model_family(last_request_model(path))}
        rec["api_error"] = err
        msg = f"{s.display}'s last turn ended on an API error: {err}"
        self.log(msg)
        self.herdr.notify(f"codeteam {self.team.product}: {s.display} hit an API error", err)
        _note(self, key, msg + ". It takes mail as usual; codeteam reports this only once.")
    elif stall["resumed"] and not stall["failed_noted"]:
        stall["failed_noted"] = True
        msg = (f"{s.display}: the resume line codeteam typed after its API error did not take; its turn ended on an "
               f"API error again ({err}). codeteam types no second line; mail still reaches it")
        self.log(msg + ("" if key == "orc" else "; NOTE to the orchestrator"))
        _note(self, key, msg + ".")


def _note(self, key, msg):
    if key != "orc":
        self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc", msg, ride=True)
