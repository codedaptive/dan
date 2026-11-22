"""Tests for generated_key (the `[land] generated` table) and generated_crossing (which paths outside the walls may cross)."""
import pytest

from codeteam_generated_crossing import generated_crossing
from codeteam_generated_key import generated_key
from lane_walls import Walls


MANIFEST = '''[land.generated]
"mootx01/*/EmbeddedArtifactsV2.swift" = ["tooling/hooks"]
'''

CROSSING_ROWS = {
    "allowed": (
        MANIFEST, ["tooling/hooks/a.sh", "mootx01/Sources/EmbeddedArtifactsV2.swift"],
        (["mootx01/Sources/EmbeddedArtifactsV2.swift"], []),
    ),
    "input-not-changed": (
        MANIFEST, ["tooling/README.md", "mootx01/Sources/EmbeddedArtifactsV2.swift"],
        ([], ["mootx01/Sources/EmbeddedArtifactsV2.swift"]),
    ),
    "glob-not-listed": (
        MANIFEST, ["tooling/hooks/a.sh", "mootx01/Sources/Other.swift"],
        ([], ["mootx01/Sources/Other.swift"]),
    ),
    "no-generated-key": (
        '[land]\nother = true\n', ["tooling/hooks/a.sh", "mootx01/Sources/EmbeddedArtifactsV2.swift"],
        ([], ["mootx01/Sources/EmbeddedArtifactsV2.swift"]),
    ),
    "inside-walls-in-neither-list": (
        MANIFEST + '"tooling/output/*" = ["tooling/hooks"]\n',
        ["tooling/hooks/a.sh", "mootx01/Z/EmbeddedArtifactsV2.swift", "mootx01/Z/Other.swift",
         "tooling/output/result", "mootx01/A/EmbeddedArtifactsV2.swift", "mootx01/A/Other.swift"],
        (["mootx01/Z/EmbeddedArtifactsV2.swift", "mootx01/A/EmbeddedArtifactsV2.swift"],
         ["mootx01/Z/Other.swift", "mootx01/A/Other.swift"]),
    ),
    "input-outside-walls": (
        '[land.generated]\n"mootx01/Gen.swift" = ["mootx01/hooks"]\n',
        ["mootx01/hooks/x.sh", "mootx01/Gen.swift"],
        (["mootx01/Gen.swift"], ["mootx01/hooks/x.sh"]),
    ),
}


@pytest.mark.parametrize("manifest, changed, expected", CROSSING_ROWS.values(), ids=CROSSING_ROWS)
def test_generated_crossing(tmp_path, manifest, changed, expected):
    path = tmp_path / "team.toml"
    path.write_text(manifest)
    walls = Walls(lane="tooling", zone="tooling", owns=(),
                  lanes={"tooling": {"path": "tooling"}, "moot": {"path": "mootx01"}}, zone_docs={})
    assert generated_crossing(changed, walls, generated_key(path)) == expected


KEY_ROWS = {
    "mapping-with-generated": (
        {"land": {"generated": {"g/*.json": ["in/a", "in/b"]}}},
        {"g/*.json": ("in/a", "in/b")},
    ),
    "mapping-without-generated": ({}, {}),
}


@pytest.mark.parametrize("manifest, expected", KEY_ROWS.values(), ids=KEY_ROWS)
def test_generated_key(manifest, expected):
    assert generated_key(manifest) == expected
