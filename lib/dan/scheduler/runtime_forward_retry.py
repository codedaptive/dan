FORWARD_RETRY_S = 300


def forward_retry(self, st: dict, now: float) -> None:
    if self.forward_retrier is None:
        return
    meta = st.setdefault("_forward_retry", {})
    if "at" in meta and now - meta["at"] < FORWARD_RETRY_S:
        return
    meta["at"] = now
    try:
        self.forward_retrier(self.team, self)
    except Exception as e:
        self.log(f"forward retry: {type(e).__name__}: {e}")
