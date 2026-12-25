# codechi:test rit
import json
import shlex
from pathlib import Path

from codeteam2.program import loop_session, open_runtime, open_team
from dan.adapters.terminals import SocketTerminals
from dan.contracts.program import status_agent
from dan.contracts.program.hc_terminals import hc_live
from dan.manifest.seats import seat_name
from dan.manifest.tab_of import tab_of
from dan.scheduler.orchestrator_display import orchestrator_display
from dan.scheduler.run_record import record_start
from dan.seat.seat_labels import seat_labels
from dan.seat.start_seat import start_seat
from dan.seat.stop_seat import stop_seat
from dan.seat.turn_end import TurnEnd
from dan.testing.scheduler_panes import FakeHerdr, owned


def test_scheduler_seat_end_to_end(tmp_path, monkeypatch, hc_live, bounded, stand_in_prompt):
    home, repo = tmp_path / "home", tmp_path / "repo"
    home.mkdir()
    repo.mkdir()
    agent = Path(status_agent.__file__).resolve()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    monkeypatch.setenv("CODETEAM_CLAUDE_BIN", str(agent))
    loop_session.cache_clear()
    address = None
    terminals = SocketTerminals(str(hc_live[0]))
    try:
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'product = "e2eteam"\nrepo = {json.dumps(str(repo))}\n'
            f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
            'repo_name = "e2eteam"\nbase = "main"\nmodel = "claude-opus-5-5"\n'
        )
        team = open_team(manifest)
        team.ports.seats.session.team_file.write_text('{"lanes": {}}')
        session = team.session("orc")
        script, _ = team.write_launch_script(session, first_prompt="First prompt")
        line = next(line for line in script.read_text().splitlines() if line.startswith("exec "))
        assert shlex.split(line)[1] == str(agent)
        tab = tab_of(session, team.data.assistants, orchestrator_display(team),
                     seat_name(team.data.manifest, "lander"))
        observed = []
        events = terminals.events(labels=seat_labels(team.product, session.agent), idle=10)

        def recorded_events():
            for event in events:
                observed.append(event)
                yield event

        stream = recorded_events()
        address = bounded("seat start", lambda: start_seat(
            terminals, session.agent, str(repo), str(script), team.product, "staff", tab))
        assert terminals.get(address).labels == {
            "dan.team": "e2eteam", "dan.zone": "staff", "dan.seat": "e2eteam-orc",
            "herdr.space": "e2eteam", "herdr.tab": "Orchestrator",
        }
        saved = team.load_state()
        record_start(saved.setdefault(session.key, {}), address, 1.0, "mail", None)
        team.save_state(saved)
        first = bounded("first turn end", lambda: TurnEnd.read(terminals, stream, address, 0))
        assert first is not None and first.state == "done"
        assert any(e.type == "turn" and e.terminal == address and e.turn == first.turn
                   and e.state == "done" for e in observed)
        assert stand_in_prompt(tmp_path, 1) == b"First prompt"

        herdr = FakeHerdr({session.agent: "idle"})
        herdr.screen = "❯ "
        herdr.births[session.agent] = 1000.0
        state = {session.key: {"first_turn_seen": True}}
        owned(herdr, {session.agent: state[session.key]}, session.agent)
        runtime = open_runtime(team, herdr=herdr, terminals=terminals)
        try:
            mid = runtime.store.add("general", "sender", "MESSAGE", "orc", "orc", "Hello\nsecond line")
            message = runtime.store.get(mid)
            text = runtime.message_text(session, [message])
            assert "\n" in text
            bounded("message delivery", lambda: runtime.deliver(session, mid, state))
            assert state[session.key].get("last_mids") == [mid]
            second = bounded("delivered turn end",
                              lambda: TurnEnd.read(terminals, stream, address, first.turn))
            assert second is not None and second.state == "done" and second.turn > first.turn
            assert any(e.type == "turn" and e.terminal == address and e.turn == second.turn
                       and e.state == "done" for e in observed)
            assert stand_in_prompt(tmp_path, 2) == text.encode("utf-8")
            assert runtime.store.get(mid)["state"] == "delivered"
        finally:
            runtime.store.close()

        finished = terminals.events(labels=seat_labels(team.product, session.agent), idle=10)
        stop_seat(terminals, address)
        event = bounded("finished event", lambda: next(e for e in finished
                         if e.type == "finished" and e.terminal == address))
        assert event.exit_code == 0
    finally:
        if address is not None and terminals.get(address).state == "live":
            terminals.kill(address)
        loop_session.cache_clear()
