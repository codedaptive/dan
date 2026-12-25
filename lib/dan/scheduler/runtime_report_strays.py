"""Runtime.report_strays: a live terminal with a seat's labels that the seat's record does not name, told once."""
from dan.manifest.seats import seat_name


def report_strays(self, st: dict, listed) -> None:
    """Log each stray in listed and send the orchestrator one NOTE about it, once per address while this loop runs.
    The state file is read again under the lock a start holds from its run to its record, so a start made since st
    was loaded is not a stray."""
    seats = {s.agent: s for s in self.team.sessions()}
    found = [(t.address, seats[t.labels["dan.seat"]]) for t in listed
             if t.labels.get("dan.seat") in seats and t.address not in self.strays_reported]
    found = [(address, s) for address, s in found if st.get(s.key, {}).get("address") != address]
    if not found:
        return
    with self.team.state_lock():
        saved = self.team._read_state()
    for address, s in found:
        recorded = saved.get(s.key, {}).get("address")
        if recorded == address:
            continue
        text = (f"{s.display}: live terminal {address} carries its labels, but its record names "
                f"{recorded or 'no terminal'}; the loop leaves {address} alone.")
        self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", text)
        self.log(f"stray terminal: {text}")
        self.strays_reported.add(address)
