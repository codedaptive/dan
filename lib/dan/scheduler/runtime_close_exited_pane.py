"""Runtime._close_exited_pane: the bare-shell pane of a stopped session closed."""
from dan.model.errors import HerdrError
from dan.model.scheduler import START_GRACE_S


def _close_exited_pane(self, key: str, rec: dict, status: str, pane: str | None, now: float) -> None:
    # Recheck under the start lock so a stale tick cannot close a newer start's pane.
    with self.team.state_lock():
        if self.team._read_state().get(key, {}).get("starting_at") != rec.get("starting_at"):
            return
        rec["close_pane_at"] = None
        if status != "absent" or not pane or (rec.get("starting_at") or 0) >= now - START_GRACE_S:
            return
        try:
            self.herdr.pane_close(pane)
            self.log(f"{key}: closed its pane {pane} after it exited")
        except HerdrError as e:
            self.log(f"{key}: close pane {pane}: {e}")
