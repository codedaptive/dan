from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED

from .codex_seat import codex_seat
from .ended_on_api_error import ended_on_api_error
from .last_request_model import last_request_model
from .model_family import model_family
from .screen_for_seat import screen_for_seat
from .seat_turn import seat_turn


def check_api_error(self, key, rec):
    if (rec.get("api_retry") or {}).get("esc_at") is not None:
        return
    s = self.team.session(key) if hasattr(self.team, "session") else None
    if not s:
        return
    text = self.screen(s)
    err = screen_for_seat(self, s).api_error(text) if text else None
    if not err:
        return
    ended, family = _ended_on_api_error(self, s, rec)
    if not ended:
        return
    stall = rec.get("api_stall")
    if stall is None:
        rec["api_stall"] = {"since": self.clock.now(), "line": err, "resumed": False, "failed_noted": False,
                            "family": family}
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


def _ended_on_api_error(self, s: Session, rec: dict) -> tuple[bool, str | None]:
    if codex_seat(self, s.key):
        turn = seat_turn(self, s, rec)
        return (turn is not None and turn.error is not None), model_family(turn.model if turn else None)
    path = self.transcript(rec)
    if not (path and ended_on_api_error(self.files, path)):
        return False, None
    return True, model_family(last_request_model(self.files, path))


def _note(self, key, msg):
    if key != "orc":
        self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", msg, ride=True)
