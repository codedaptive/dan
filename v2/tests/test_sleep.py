"""`sleep` on a working session ends nothing and queues nothing, and says so (Orc-Tessera #4027, D373: the old reply,
"it is ended once idle", read as a pending sleep that would end a coordinator, and its two background leads, between
turns). `sleep` without --force sends /exit with the reason "sleep" (background work is spared) and --force with
"asked", and each prints a line saying which. The team and the runtime are fakes."""
import io
import sys
import pytest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import cli  # noqa: E402

COORD = SimpleNamespace(key="coord-extract", display="Coord-extract")


class FakeTeam:
    def __init__(self):
        self.saved = []

    def session(self, name):
        return COORD if name == "Coord-extract" else None

    def load_state(self):
        return {"coord-extract": {"sid": "s1"}}

    def save_state(self, st):
        self.saved.append(st)


class FakeRuntime:
    def __init__(self, status):
        self.status, self.stopped, self.reasons = status, [], []

    def workspace(self):
        return "w"

    def observe(self, ws):
        return {"coord-extract": (self.status,)}

    def stop(self, s, st, reason="asked"):
        self.stopped.append(s.key)
        self.reasons.append(reason)
        return True


@pytest.mark.parametrize("status, force, stopped, saved_count, reasons, force_token", [
    pytest.param("working", False, [], 0, None, False, id="working"),
    pytest.param("idle", False, ["coord-extract"], 1, ["sleep"], True, id="idle"),
    pytest.param("working", True, ["coord-extract"], None, ["asked"], False, id="forced"),
])
def test_cmd_sleep(status, force, stopped, saved_count, reasons, force_token):
    team, rt, out = FakeTeam(), FakeRuntime(status), io.StringIO()
    with redirect_stdout(out):
        cli.cmd_sleep(team, rt, SimpleNamespace(name="Coord-extract", force=force))
    assert rt.stopped == stopped
    if saved_count is not None:
        assert len(team.saved) == saved_count
    if reasons is not None:
        assert rt.reasons == reasons
    if force_token:
        assert "--force" in out.getvalue()
