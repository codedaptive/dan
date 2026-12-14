"""Runtime._waits: whether the next acting step waits for a fresh observation
(runtime_tick.py and check_agents.py ask it)."""


def _waits(self):
    # True when this client acted at or after its last observation: the next acting step waits for a fresh one.
    # Both stamps are monotonic so a wall-clock step cannot put an action before its observation.
    la = getattr(self.herdr, "last_action", None)
    return la is not None and la >= self.obs_at
