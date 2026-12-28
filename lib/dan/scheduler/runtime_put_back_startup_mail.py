"""Runtime._put_back_startup_mail: the mail of a first prompt that never ran, back in the queue."""


def _put_back_startup_mail(self, key: str, rec: dict, reason: str) -> None:
    """Under the state lock, and only while the saved start is still rec's, so a stale tick cannot reclaim mail from a
    newer start. reason opens the log line."""
    with self.team.state_lock():
        if self.team._read_state().get(key, {}).get("starting_at") != rec.get("starting_at"):
            return
        for mid in rec["startup_mids"]:
            self.store.mark(mid, "queued", "its first prompt never ran; put back", only_from="delivered")
        self.log(f"{key}: {reason}; {len(rec['startup_mids'])} message(s) from its first prompt put back")
        rec["startup_mids"] = []
