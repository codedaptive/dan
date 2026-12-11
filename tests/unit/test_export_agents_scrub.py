import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from export_agents.leak_grep import leak_grep
from export_agents.private_terms import load_private_terms
from export_agents.scrub_text import scrub_text


@pytest.mark.parametrize(
    "text,source,expected,notes",
    [
        pytest.param("Keep this. Visit /Users/example/private. Keep that.", "roles/a.md",
                     "Keep this. Keep that.", ["roles/a.md:1: rule 1"], id="rule-1-private-path"),
        pytest.param("Use OMEGA. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 2"], id="rule-2-machine-case"),
        pytest.param("Use tessera. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 3"], id="rule-3-other-product"),
        pytest.param("Run CodeGraph. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 3"], id="rule-3-codegraph"),
        pytest.param("Use ANTHROPIC_BASE_URL. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 4"], id="rule-4-model-proxy"),
        pytest.param("Keep this (R-12).", "rules/a.md", "Keep this.",
                     ["rules/a.md:1: rule 5"], id="rule-5-ruling-id"),
        pytest.param("Keep this (2026-12-10).", "rules/a.md", "Keep this.",
                     ["rules/a.md:1: rule 5"], id="rule-5-ruling-date"),
        pytest.param('Bob: "The old ruling." Keep this.', "rules/a.md", "Keep this.",
                     ["rules/a.md:1: rule 5"], id="rule-5-quoted-ruling"),
        pytest.param("8. Keep this.\n9. The harness rule.\n10. The build rule.\n11. Keep that.",
                     "rules/global.md", "8. Keep this.\n11. Keep that.",
                     ["rules/global.md:2: rule 5", "rules/global.md:3: rule 5"],
                     id="rule-5-global-items-preserve-numbering"),
        pytest.param("Bob decides. Ask Bob's team.", "rules/a.md",
                     "The owner decides. Ask the owner's team.", [], id="rule-5-owner"),
        pytest.param("ZUTs and ZITs and RITs are settled for the mission.", "rules/a.md",
                     "unit tests and zone tests and cross-zone tests are decided for the goal.",
                     [], id="rule-5-jargon"),
        pytest.param("Connect to localhost:8123. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 6"], id="rule-6-local-port"),
        pytest.param("Call moot_recall_precise. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 6"], id="rule-6-memory-call"),
        pytest.param("Ask ZORK's team.", "roles/a.md", "Ask Reviewer's team.", [],
                     id="rule-7-possessive-case"),
        pytest.param("Ask zork-two and zork.", "roles/a.md", "Ask Comment checker and Reviewer.",
                     [], id="rule-7-longest-first"),
        pytest.param("Ask blip. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 7"], id="rule-7-none-drops-sentence"),
        pytest.param("Use voice-example. Keep this.", "roles/a.md", "Keep this.",
                     ["roles/a.md:1: rule 7"], id="rule-7-voice-skill"),
        pytest.param("Ask Orc-demo, Designer-demo, and Coord-build.", "roles/a.md",
                     "Ask Orchestrator, Designer, and Coordinator-build.", [],
                     id="rule-7-name-prefixes"),
        pytest.param("A wrapped paragraph\n  with spacing.\n", "roles/a.md",
                     "A wrapped paragraph\n  with spacing.\n", [], id="untouched-byte-for-byte"),
        pytest.param("Use mcp__plugin_moot_memory.", "roles/a.md",
                     "Use mcp__plugin_moot_memory.", [], id="identifier-exception"),
        pytest.param("Use codeteam, codeteam-shared, codeteam-land, codeteam2, ccjin, cctao, ccwuji and ccting.",
                     "roles/a.md", "Use codeteam, codeteam-shared, codeteam-land, codeteam2, ccjin, cctao, ccwuji and ccting.",
                     [], id="dan-tools-kept"),
        pytest.param("- Keep this.\n  Visit /Users/example/private.\n  Keep that.", "skills/a.md",
                     "- Keep this. Keep that.", ["skills/a.md:2: rule 1"],
                     id="drop-note-line-no-dropped-text"),
    ],
)
def test_scrub_text(text, source, expected, notes):
    personas = {"zork": "Reviewer", "zork-two": "Comment checker", "blip": None}
    assert scrub_text(text, personas, source) == (expected, notes)


@pytest.mark.parametrize(
    "content,expected,probes",
    [
        pytest.param("# comment\nSecret\nneedle  (i)\n", ["Secret", "needle  (i)"],
                     [("Secret", True), ("secret", False), ("NEEDLE", True)],
                     id="comments-and-case-flags"),
        pytest.param("item[0-9]+\n", ["item[0-9]+"],
                     [("item42", True), ("item", False)], id="regex-compiled"),
    ],
)
def test_load_private_terms(tmp_path, content, expected, probes):
    path = tmp_path / "terms.txt"
    path.write_text(content, encoding="utf-8")
    terms = load_private_terms(path)
    assert [written for written, _ in terms] == expected
    assert [any(pattern.search(value) for _, pattern in terms) for value, _ in probes] == [
        result for _, result in probes
    ]


@pytest.mark.parametrize(
    "files,terms,expected",
    [
        pytest.param({"agents/a.md": "First line\nA Secret here\n"},
                     [("Secret", re.compile("Secret"))], ["agents/a.md:2: Secret"],
                     id="line-hit-number-and-written-term"),
        pytest.param({"agents/a.md": "A SECRET here"},
                     [("secret  (i)", re.compile("secret", re.IGNORECASE))],
                     ["agents/a.md:1: secret  (i)"], id="case-insensitive-term"),
        pytest.param({"agents/a.md": "A SECRET here"},
                     [("secret", re.compile("secret"))], [], id="case-sensitive-no-match"),
        pytest.param({"agents/secret.md": "clean"}, [("secret", re.compile("secret"))],
                     ["agents/secret.md: secret"], id="path-hit"),
    ],
)
def test_leak_grep(files, terms, expected):
    assert leak_grep(files, terms) == expected
