from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.director_report_location import director_report_location

DIRECTOR_REFUSAL = (
    "a Director seat is read-only: {name} refused. Use Read, Glob, Grep, ToolSearch, "
    "the task list, Ting, moot reads, "
    "report filing, journal and facts, or Bash for codeteam2 status, codeteam-question and codeteam2 say "
    "to your orchestrator, a designer, Bob or creator."
)

_TING_TOOLS = {"explore", "search", "callers", "impact", "affected"}

_MOOT_TOOLS = {
    "moot_write_journal", "moot_file_fact", "moot_retire_fact",
    "moot_memory_get", "moot_memory_list", "moot_memory_recall_transcript",
    "moot_read_journal", "moot_estate_ping", "moot_estate_status", "moot_estate_map",
    "moot_help", "moot_list_lenses", "moot_list_recipes", "moot_fact_timeline",
    "moot_connection_map", "moot_dataset_query", "moot_dataset_stats", "moot_synthesize",
    "moot_federated_recall", "moot_hunt_contradictions", "moot_drain_status",
    "moot_rebuild_status", "moot_vault_status", "moot_monitoring_status", "moot_timing_report",
}


def _moot_allowed(name: str) -> bool:
    match name.split("__"):
        case ["mcp", server, tool] if "moot" in server:
            return (tool in _MOOT_TOOLS or "search" in tool
                    or tool.startswith(("moot_recall_", "moot_lens_")))
    return False


def _memory_allowed(ctx, name: str, inp: dict) -> bool:
    match name.split("__"):
        case ["mcp", server, "moot_file_memory"] if "moot" in server:
            return director_report_location(ctx, inp.get("location"))
    return False


def _ting_allowed(name: str) -> bool:
    match name.split("__"):
        case ["mcp", server, tool] if "ccting" in server:
            return tool in _TING_TOOLS
    return False


def director_refusal(ctx, name: str, inp: dict, cwd: str) -> str | None:
    if (name in ("Read", "Glob", "Grep", "ToolSearch",
                 "TaskCreate", "TaskUpdate", "TaskList", "TaskGet")
            or _moot_allowed(name or "") or _ting_allowed(name or "")
            or _memory_allowed(ctx, name or "", inp)):
        return None
    if name == "Bash":
        command = inp.get("command", "")
        if any(mark in command for mark in ("`", "$", "<<", "<(", ">(")):
            return DIRECTOR_REFUSAL.format(name=name)
        try:
            tokens(command)
            if not any(">" in token for token in tokens(command, neutral=True)):
                return None
        except ValueError:
            pass
    return DIRECTOR_REFUSAL.format(name=name)
