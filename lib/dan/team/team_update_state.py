"""Team.update_state, bound in the class body in team/team.py."""


def update_state(self, key: str, fields: dict) -> None:
    with self.state_lock():
        st = self._read_state()
        st.setdefault(key, {}).update(fields)
        self._write_state(st)
