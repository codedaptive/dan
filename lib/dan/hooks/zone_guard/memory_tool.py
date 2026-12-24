_SCOPES = {
    "mcp__moot_repo__": "repo",
    "mcp__moot_central__": "central",
    "mcp__plugin_mootx01_memory__": "repo",
}

_READ_TOOLS = frozenset({
    "moot_estate_ping", "moot_estate_status", "moot_estate_map", "moot_help",
    "moot_memory_search", "moot_memory_get", "moot_memory_list", "moot_memory_recall_transcript",
    "moot_recall_precise", "moot_recall_shaped", "moot_recall_distilled", "moot_recall_similar",
    "moot_recall_temporal", "moot_recall_vague", "moot_recall_walk", "moot_recall_connected",
    "moot_federated_recall", "moot_fact_search", "moot_fact_timeline", "moot_connection_search",
    "moot_connection_map", "moot_dataset_query", "moot_dataset_stats", "moot_read_journal",
    "moot_list_lenses", "moot_list_recipes", "moot_synthesize", "moot_hunt_contradictions",
    "moot_drain_status", "moot_rebuild_status", "moot_monitoring_status", "moot_vault_status",
    "moot_timing_report", "moot_lens_anticipate", "moot_lens_apriori", "moot_lens_associations",
    "moot_lens_bias", "moot_lens_cohesion", "moot_lens_complexity", "moot_lens_concepts",
    "moot_lens_constellation", "moot_lens_contradiction", "moot_lens_divergence", "moot_lens_drift",
    "moot_lens_free_association", "moot_lens_keystones", "moot_lens_latent_themes", "moot_lens_moment",
    "moot_lens_node_motion", "moot_lens_overlap", "moot_lens_partial_cue", "moot_lens_precedence",
    "moot_lens_rhythm", "moot_lens_successors", "moot_lens_theme_weather", "moot_lens_trust_synthesis",
})


def memory_tool(name: str) -> tuple[str, str] | None:
    for prefix, scope in _SCOPES.items():
        if name.startswith(prefix):
            return scope, "read" if name[len(prefix):] in _READ_TOOLS else "write"
    return None
