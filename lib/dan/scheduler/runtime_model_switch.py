from dan.manifest.seats import seat_name
from dan.model.team import Session

from .finished_turn import finished_turn
from .model_refusal import model_refusal
from .turn_source import TurnSource


def _new_turn(switch: dict, epoch: float | None) -> bool:
    if not switch:
        return True
    return epoch is not None and (switch["epoch"] is None or epoch > switch["epoch"])


def model_switch(self, s: Session, st: dict, status: str) -> None:
    rec = st.setdefault(s.key, {})
    if TurnSource.disabled(self, s, rec):
        return
    switch = rec.get("model_switch") or {}
    path = self.transcript(rec)
    turn = finished_turn(self.files, path) if path else None
    if turn:
        epoch, model = turn
        manifest = self.team.data.manifest
        refusal = model_refusal("claude", model, manifest.get("routing"))
        if refusal is not None and _new_turn(switch, epoch):
            switch = rec["model_switch"] = {
                "epoch": epoch, "model": model, "refusal": refusal, "stop_due": True,
            }
            text = (f"{s.display}: /model switch (from its transcript) to {model} refused: {refusal}. "
                    "The loop is stopping the seat, retries until the stop lands, and does not switch the model back.")
            self.store.add("general", "codeteam", "NOTE", seat_name(manifest, "orchestrator"), "orc", text)
            self.log(f"model_switch: {text}")
    if switch.get("stop_due") and (status == "absent" or self.stop(s, st, "sleep")):
        switch["stop_due"] = False
