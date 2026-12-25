"""A seat running on the runtime's terminals, with its start on record."""


def put_seat(rt, seat, tab: str, *, reason: str = "mail", previous_address: str | None = None) -> str:
    terminals = rt.ports.open_terminals(rt.ports.child_env())
    labels = {"dan.team": rt.team.product, "dan.seat": seat.agent, "dan.zone": seat.kind,
              "herdr.space": rt.team.product, "herdr.tab": tab}
    terminal = terminals.run(seat.agent, str(seat.cwd), ["bash", str(seat.cwd / "launch.sh")], labels=labels)
    state = rt.team.load_state()
    state.setdefault(seat.key, {}).update(address=terminal.address, started_at=rt.clock.now(), reason=reason, parent="",
                                          previous_address=previous_address, ended_at=None, exit_code=None)
    rt.team.save_state(state)
    return terminal.address
