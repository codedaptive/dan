"""The bake-off rules from effort_guard_bakeoff, read as attributes of this module (`bakeoff_rules.is_bakeoff`):
when that module fails to import, only the fallback is_bakeoff exists, so no bake-off path is reached."""
try:
    from effort_guard_bakeoff import bakeoff_effort, bakeoff_row, is_bakeoff
except Exception:
    # A broken rule module must never stop an agent start: every agent then gets the plain drop.
    def is_bakeoff(tool_input):
        return False
