# codechi:test zit
import json
from contextlib import closing
from unittest.mock import Mock

from dan.adapters.files import LocalFiles
from dan.adapters.mailstore import SqliteMailStore
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from loop_support import SCREEN_EMPTY, make_runtime


def test_codex_mail_waits_for_thread_record(tmp_path, team_inputs):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
    seat = team.session("a")
    seat.harness = "codex"
    session_dir = team.ports.seats.launch_target(team.team_json(), seat.key).session_dir
    panes = FakeHerdr({seat.agent: "idle"})
    panes.screen = SCREEN_EMPTY
    panes.births[seat.agent] = 1000.0
    transport = Mock()
    transport.queue.return_value = True
    transport.deliver.return_value = True
    with closing(SqliteMailStore(tmp_path / "messages.db", files=LocalFiles(), clock=loop.clock)) as store:
        rt = make_runtime(team, log=[].append, herdr=panes, store=store, transport=transport)
        address = put_seat(rt, seat, "a")
        rt.terminals.report(address, "idle")
        mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "waiting work")
        st = team.load_state()
        rt.deliver(seat, [mid], st)
        assert store.get(mid)["state"] == "queued"
        transport.queue.assert_not_called()
        transport.deliver.assert_not_called()

        rt.files.ensure_folder(session_dir)
        thread_path = session_dir / ".thread.json"
        record = json.dumps({"thread_id": "thread-later", "rollout": "/rollouts/later.jsonl"})
        rt.files.write(thread_path, record)
        team.ports.files.ensure_folder(session_dir)
        team.ports.files.write(thread_path, record)
        rt.deliver(seat, [mid], st)
        assert store.get(mid)["state"] == "delivered"
        transport.queue.assert_called_once()
        thread, text = transport.queue.call_args.args
        assert thread == "thread-later"
        assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\nwaiting work")
        transport.deliver.assert_not_called()
        assert st[seat.key]["deliveries"] == [
            {"mid": mid, "address": address, "attempt": 1, "path": "codex queue"}
        ]
        assert rt.files.read_text(thread_path) == record
