"""Team._write_state, bound in the class body in team/team.py."""
import json


def _write_state(self, st: dict) -> None:
    self.ports.files.write_atomic(self.state_path(), json.dumps(st, indent=1, sort_keys=True))
