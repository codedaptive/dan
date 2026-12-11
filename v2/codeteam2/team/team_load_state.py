"""Team.load_state, bound in the class body in team/team.py."""


def load_state(self) -> dict:
    # Wait for an in-progress start's two writes so readers cannot save its intermediate record.
    with self.state_lock():
        return self._read_state()
