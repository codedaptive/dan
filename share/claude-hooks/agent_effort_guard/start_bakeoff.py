from agent_effort_guard import bakeoff_rules
from agent_effort_guard.allow import allow
from agent_effort_guard.append_row import append_row


def start_bakeoff(inp, session, t):
    append_row(bakeoff_rules.bakeoff_row(inp, session, t))
    if bakeoff_rules.bakeoff_effort(inp) != "dropped":
        return
    model = f"model {inp['model']!r}" if inp.get("model") else "no model given"
    allow(f"{inp['subagent_type']} started with {model}; the effort {inp['effort']!r} was "
          "dropped, as a bake-off may set only medium, high or xhigh",
          {k: v for k, v in inp.items() if k != "effort"})
