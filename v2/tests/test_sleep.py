# codechi:test rit
"""`sleep` on a working session ends nothing and queues nothing, and says so (Orc-Tessera #4027, D373: the old reply,
"it is ended once idle", read as a pending sleep that would end a coordinator, and its two background leads, between
turns). `sleep` without --force sends /exit with the reason "sleep" (background work is spared) and --force with
"asked", and each prints a line saying which. The refusal to stop a session the loop just restarted, and the forced
stop's exit-dialog answer (Exit and stop tasks), are proven for real in test_cmd_scheduler.py
(test_real_cmd_sleep). The team and the runtime are fakes."""
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.record_start import record_start
from dan.testing.commands import commands
from dan.cli.cmd_sleep import cmd_sleep
import io
import pytest
from contextlib import redirect_stdout
from types import SimpleNamespace


COORD = SimpleNamespace(key="coord-extract", agent="coord-extract", display="Coord-extract")


class FakeTeam:
    product = "demo"

    def __init__(self):
        self.saved = []
        self.rec = {"sid": "s1"}

    def sessions(self):
        return [COORD]

    def session(self, name):
        return COORD if name == "Coord-extract" else None

    managed = session

    def load_state(self):
        return {COORD.key: self.rec.copy()}

    def save_state(self, st, base=None):
        self.saved.append(st)


class FakeRuntime:
    def __init__(self, team, status, background=False):
        self.stopped, self.reasons = [], []
        self.background = background
        self.terminals = FakeTerminals()
        term = self.terminals.run(COORD.key, "/work", ["bash"],
                                  labels={"dan.team": team.product, "dan.seat": COORD.agent})
        self.terminals.report(term.address, status)
        record_start(team.rec, term.address, 1000, "mail", None)

    def stop(self, s, st, reason="asked"):
        self.stopped.append(s.key)
        self.reasons.append(reason)
        if self.background:
            st[s.key]["bg_until"] = 4_000_000_000
            return False
        return True


@pytest.mark.parametrize("status, force, background, stopped, saved_count, reasons, included, excluded", [
    pytest.param("working", False, False, [], 0, None, ["not ended, and nothing is queued"], ["ended once idle"],
                 id="working"),
    pytest.param("idle", False, False, ["coord-extract"], 1, ["sleep"], ["background work", "--force"], [], id="idle"),
    pytest.param("working", True, False, ["coord-extract"], None, ["asked"], [], [], id="forced"),
    pytest.param("idle", False, True, ["coord-extract"], 1, ["sleep"],
                 ["background work", "--force"], ["unsent text"], id="background-held"),
])
def test_cmd_sleep(status, force, background, stopped, saved_count, reasons, included, excluded):
    team, out = FakeTeam(), io.StringIO()
    rt = FakeRuntime(team, status, background)
    with redirect_stdout(out):
        cmd_sleep(commands(), team, rt, SimpleNamespace(name="Coord-extract", force=force))
    assert rt.stopped == stopped
    if saved_count is not None:
        assert len(team.saved) == saved_count
    if reasons is not None:
        assert rt.reasons == reasons
    for text in included:
        assert text in out.getvalue()
    for text in excluded:
        assert text not in out.getvalue()
