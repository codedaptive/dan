from .ct2 import ct2
from .focused_agent import focused_agent
from .focused_team import focused_team


def _session_cmd(ports, verb, a):
    mf, agent = focused_team(ports), focused_agent(ports)
    if not mf or not agent:
        ports.panes.notify("codeteam", f"{verb}: focus a codeteam session's pane first")
        return
    r = ct2(ports, verb, mf, agent, capture=True)
    ports.panes.notify(f"codeteam {verb}", ((r.text() or r.error_text()).strip() or "done")[-300:])


def cmd_sleep(ports, a):
    _session_cmd(ports, "sleep", a)
