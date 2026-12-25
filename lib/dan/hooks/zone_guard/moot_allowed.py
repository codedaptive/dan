_MOOT_TOOLS = {
    "moot_file_memory", "moot_write_journal", "moot_file_fact", "moot_retire_fact",
    "moot_memory_get", "moot_memory_list", "moot_memory_recall_transcript",
    "moot_read_journal", "moot_estate_ping", "moot_estate_status", "moot_estate_map",
    "moot_help", "moot_list_lenses", "moot_list_recipes", "moot_fact_timeline",
    "moot_connection_map", "moot_dataset_query", "moot_dataset_stats", "moot_synthesize",
    "moot_federated_recall", "moot_hunt_contradictions", "moot_drain_status",
    "moot_rebuild_status", "moot_vault_status", "moot_monitoring_status", "moot_timing_report",
}


def moot_allowed(name: str) -> bool:
    match name.split("__"):
        case ["mcp", server, tool] if "moot" in server:
            return (tool in _MOOT_TOOLS or "search" in tool
                    or tool.startswith(("moot_recall_", "moot_lens_")))
    return False
