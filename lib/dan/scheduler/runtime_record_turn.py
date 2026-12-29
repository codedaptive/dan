"""Runtime.record_turn: a seat's finished turn, written to the machine-wide record (SPEC-api-retry-wait-2026-12-02 §2.1)."""
from .finished_turn import finished_turn
from .model_family import model_family
from .record_model_turn import record_model_turn
from .turn_source import TurnSource


def record_turn(self, key, rec):
    """When the session's transcript shows a finished turn (its last answer from a model, not an API error), records
    its epoch for the model's family, so every loop on the machine can see that family answers again. A record that
    cannot be written (an OSError) is logged with the session's key, never raised, so the tick goes on."""
    path = self.transcript(rec)
    if isinstance(path, TurnSource):
        rec.update(path.spend(self.files))
    turn = finished_turn(self.files, path) if path else None
    family = model_family(turn[1]) if turn else None
    if family and turn[0] is not None:
        try:
            record_model_turn(self.files, family, turn[0], self.ports.model_turns())
        except OSError as e:
            self.log(f"record_turn {key}: {e}")
