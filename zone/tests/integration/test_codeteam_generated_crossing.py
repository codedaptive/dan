# codechi:test zit
"""Tests for generated_crossing (which paths outside the walls may cross)."""
import tomllib

import pytest

from dan.paths.walls import Walls, generated_crossing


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
    "bare-generated-name-any-folder": (
        '[land.generated]\n"EmbeddedArtifactsV2.swift" = ["tooling/hooks"]\n',
        ["tooling/hooks/a.sh", "mootx01/Sources/EmbeddedArtifactsV2.swift"],
        (["mootx01/Sources/EmbeddedArtifactsV2.swift"], []),
    ),
    "bare-input-name-any-folder": (
        '[land.generated]\n"mootx01/Gen.swift" = ["digest.json"]\n',
        ["tooling/x/digest.json", "mootx01/Gen.swift"],
        (["mootx01/Gen.swift"], []),
    ),
    "slash-glob-stays-full-path": (
        '[land.generated]\n"Sources/EmbeddedArtifactsV2.swift" = ["tooling/hooks"]\n',
        ["tooling/hooks/a.sh", "mootx01/Sources/EmbeddedArtifactsV2.swift"],
        ([], ["mootx01/Sources/EmbeddedArtifactsV2.swift"]),
    ),
}


@pytest.mark.parametrize("manifest, changed, expected", CROSSING_ROWS.values(), ids=CROSSING_ROWS)
def test_generated_crossing(manifest, changed, expected):
    generated = {name: tuple(inputs) for name, inputs in tomllib.loads(manifest)["land"]["generated"].items()}
    walls = Walls(lane="tooling", zone="tooling", owns=(),
                  lanes={"tooling": {"path": "tooling"}, "moot": {"path": "mootx01"}}, zone_docs={})
    assert generated_crossing(changed, walls, generated) == expected

