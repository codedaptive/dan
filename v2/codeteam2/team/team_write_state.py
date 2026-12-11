"""Team._write_state, bound in the class body in team/team.py."""
import json
import os


def _write_state(self, st: dict) -> None:
    # Separate temp names keep processes from clobbering each other's staged writes.
    tmp = self.state_path().with_name(f"state.json.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(st, indent=1, sort_keys=True))
    tmp.replace(self.state_path())
