# codechi:test zut
import pytest

from dan.hooks.zone_guard.memory_tool import memory_tool


@pytest.mark.parametrize("name, expected", [
    pytest.param("mcp__moot_repo__moot_memory_search", ("repo", "read"), id="repo-read"),
    pytest.param("mcp__moot_repo__moot_file_memory", ("repo", "write"), id="repo-write"),
    pytest.param("mcp__moot_central__moot_fact_search", ("central", "read"), id="central-read"),
    pytest.param("mcp__moot_central__moot_write_journal", ("central", "write"), id="central-write"),
    pytest.param("mcp__plugin_mootx01_memory__moot_read_journal", ("repo", "read"), id="plugin-read"),
    pytest.param("mcp__plugin_mootx01_memory__moot_withdraw_memory", ("repo", "write"), id="plugin-write"),
    pytest.param("mcp__moot_repo__moot_propose_contradictions", ("repo", "write"), id="propose-persists"),
    pytest.param("mcp__moot_repo__moot_brand_new", ("repo", "write"), id="unknown-tool"),
    pytest.param("mcp__moot_repo__", ("repo", "write"), id="empty-rest"),
    pytest.param("mcp__moot_repo__moot_monitoring_set", ("repo", "write"), id="write-resembling-read"),
    pytest.param("Read", None, id="read-tool"),
    pytest.param("Bash", None, id="bash-tool"),
    pytest.param("mcp__ccting__explore", None, id="other-server"),
    pytest.param("mcp__moot_repox__moot_memory_search", None, id="near-miss"),
    pytest.param("mcp__MOOT_REPO__moot_memory_search", None, id="case-sensitive"),
    pytest.param("mcp__plugin_mootx01_memory_moot_memory_search", None, id="missing-underscore"),
])
def test_memory_tool(name, expected):
    assert memory_tool(name) == expected


@pytest.mark.parametrize("tool", [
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
], ids=str)
def test_memory_tool_read_list(tool):
    assert memory_tool(f"mcp__moot_central__{tool}") == ("central", "read")
