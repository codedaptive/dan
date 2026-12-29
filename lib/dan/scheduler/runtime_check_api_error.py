"""Runtime.check_api_error: a turn that ended on an API error opens a stall, reported once
(SPEC-api-retry-wait-2026-12-02 §3)."""
from dan.manifest.seats import seat_name

from .ended_on_api_error import ended_on_api_error
from .last_request_model import last_request_model
from .model_family import model_family
from .turn_source import TurnSource


def check_api_error(self, key, rec, end):
    """Called by watch_events for each turn end of a managed session. A turn ended on an API error when its event's
    state is `error` and its transcript's last answer is Claude Code's API error record (ended_on_api_error, §3.1).
    The event's message is the line. Such a turn opens the stall, rec["api_stall"], with the family of the model its
    last api-request named; runtime_api_stall resumes and ends it. The stall is reported once: logged, a herdr notice
    to Bob, and a NOTE for the orchestrator's next prompt (none about the orchestrator itself). A turn that ends on an
    API error again while the stall is open after its resume line gets one NOTE that the resume did not take, and
    nothing more. Nothing is done while an API retry episode the loop sent its interrupt to is open: a turn the loop
    interrupted is not one that ended on an error (§2.6). An episode with no interrupt does not stop the check: a wait
    Claude Code ends with an error by itself is a turn that ended on one (§3). The session otherwise takes mail as
    usual."""
    if end.state != "error":
        return
    if (rec.get("api_retry") or {}).get("esc_at") is not None:
        return
    s = self.team.managed(key)
    if not s:
        return
    path = self.transcript(rec)
    if not (path and ended_on_api_error(self.files, path)):
        return
    turn = path.turn(self.files) if isinstance(path, TurnSource) else None
    line = turn.error if turn else end.msg
    stall = rec.get("api_stall")
    if stall is None:
        rec["api_stall"] = {"since": self.clock.now(), "line": line, "resumed": False, "failed_noted": False,
                            "family": model_family(last_request_model(self.files, path))}
        rec["api_error"] = line
        msg = f"{s.display}'s last turn ended on an API error: {line}"
        self.log(msg)
        self.herdr.notify(f"codeteam {self.team.product}: {s.display} hit an API error", line)
        _note(self, key, msg + ". It takes mail as usual; codeteam reports this only once.")
    elif stall["resumed"] and not stall["failed_noted"]:
        stall["failed_noted"] = True
        msg = (f"{s.display}: the resume line codeteam typed after its API error did not take; its turn ended on an "
               f"API error again ({line}). codeteam types no second line; mail still reaches it")
        self.log(msg + ("" if key == "orc" else "; NOTE to the orchestrator"))
        _note(self, key, msg + ".")


def _note(self, key, msg):
    if key != "orc":
        self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", msg, ride=True)
