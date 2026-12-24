# codechi:test zit
import sys
from unittest.mock import Mock

import pytest
from dan.paths.walls import Walls
from dan.ports.session import ManifestPorts
from dan.runtime.check_manifests import main
from dan.runtime.owns_overlaps import _outsider_owner


def _manifest_ports(shared_files, tmp_path, manifest):
    folder = tmp_path / "teams"
    shared_files.ensure_folder(folder)
    shared_files.write_text(folder / "t.toml", manifest)
    return ManifestPorts(stdout=lambda: sys.stdout, files=shared_files, here=tmp_path / "bin", session_team=Mock(),
                         landing_team=Mock(), history_problem=Mock(return_value=None))


@pytest.mark.parametrize(
    ("manifest", "expected"),
    [
        pytest.param(
            '''orchestrator_owns = ["teams", "tests/integration"]
[[lanes]]
name = "shared"
path = "."
owns = [
  "tests/integration/test_codeteam_mail_route.py",
]
''',
            [
                'OVERLAP t.toml: lane shared "tests/integration/test_codeteam_mail_route.py" line 6 '
                'is inside orchestrator_owns "tests/integration" line 1; orchestrator wins (orchestrator_owns)',
            ],
            id="orchestrator",
        ),
        pytest.param(
            '''[[lanes]]
name = "runtime"
path = "."
owns = [
  "lib/dan/runtime",
  "lib/dan/runtime/__init__.py",
]
[[lanes]]
name = "shared"
path = "."
owns = [
  "lib/dan/runtime/exclusions.py",
  "lib/dan/runtime/detached.py",
  "lib/dan/runtime/lane_sync.py",
  "lib/dan/runtime/terminal_start.py",
]
''',
            [
                'OVERLAP t.toml: lane shared "lib/dan/runtime/exclusions.py" line 12 '
                'is inside lane runtime "lib/dan/runtime" line 5; shared wins (longer entry)',
                'OVERLAP t.toml: lane shared "lib/dan/runtime/detached.py" line 13 '
                'is inside lane runtime "lib/dan/runtime" line 5; shared wins (longer entry)',
                'OVERLAP t.toml: lane shared "lib/dan/runtime/lane_sync.py" line 14 '
                'is inside lane runtime "lib/dan/runtime" line 5; shared wins (longer entry)',
                'OVERLAP t.toml: lane shared "lib/dan/runtime/terminal_start.py" line 15 '
                'is inside lane runtime "lib/dan/runtime" line 5; shared wins (longer entry)',
            ],
            id="longer-entry",
        ),
        pytest.param(
            '''[[lanes]]
name = "runtime"
path = "lib/dan/runtime"
[[lanes]]
name = "shared"
path = "."
owns = [
  "lib/dan",
]
''',
            [
                'OVERLAP t.toml: lane runtime "lib/dan/runtime" line 3 '
                'is inside lane shared "lib/dan" line 8; runtime wins (longer entry)',
            ],
            id="walled-zoned",
        ),
        pytest.param(
            '''orchestrator_owns = ["teams"]
[[lanes]]
name = "runtime"
path = "."
owns = [
  "lib/dan/runtime",
]
[[lanes]]
name = "shared"
path = "."
owns = [
  "lib/dan/shared",
]
''',
            [],
            id="clean",
        ),
        pytest.param(
            '''[[lanes]]
name = "runtime"
path = "lib/dan/runtime"
[[lanes]]
name = "shared"
path = "."
owns = [
  "lib/dan/runtime/x.py",
]
''',
            [
                'OVERLAP t.toml: lane shared "lib/dan/runtime/x.py" line 8 '
                'is inside lane runtime "lib/dan/runtime" line 3; runtime wins (first lane in team order)',
            ],
            id="zoned-first",
        ),
        pytest.param(
            '''[[lanes]]
name = "runtime"
path = "lib/dan/runtime"
[[lanes]]
name = "docs"
path = "."
owns = [
  "docs/reference",
]
[[lanes]]
name = "other"
path = "."
owns = [
  "docs/reference/RUNTIME_SPEC.md",
]
''',
            [
                'OVERLAP t.toml: lane other "docs/reference/RUNTIME_SPEC.md" line 14 '
                'is inside lane docs "docs/reference" line 8; runtime wins (reference doc)',
            ],
            id="reference-doc",
        ),
        pytest.param(
            '[[lanes]]\nname = "a"\npath = "."\nowns = ["""x"""""]\n'
            '[[lanes]]\nname = "b"\npath = "."\nowns = [\'x""/y\']\n',
            [
                'OVERLAP t.toml: lane b "x""/y" line 8 '
                'is inside lane a "x""" line 4; b wins (longer entry)',
            ],
            id="four-quote-basic",
        ),
        pytest.param(
            "[[lanes]]\nname = \"a\"\npath = \".\"\nowns = ['''x'''']\n"
            "[[lanes]]\nname = \"b\"\npath = \".\"\nowns = [\"x'/y\"]\n",
            [
                'OVERLAP t.toml: lane b "x\'/y" line 8 '
                'is inside lane a "x\'" line 4; b wins (longer entry)',
            ],
            id="four-quote-literal",
        ),
    ],
)
def test_owns_overlap(shared_files, tmp_path, capsys, manifest, expected):
    assert main(_manifest_ports(shared_files, tmp_path, manifest), []) == 0
    output = capsys.readouterr().out.splitlines()
    assert output[-1] == "manifests: 1 load, 0 do not"
    assert sorted(output[:-1]) == sorted(expected)


def test_outsider_owner_lockfile():
    walls = Walls(
        lane="runtime",
        zone="lib/dan/runtime",
        owns=(),
        lanes={"runtime": {"name": "runtime", "path": "lib/dan/runtime", "owns": ()}},
        zone_docs={},
    )
    assert _outsider_owner("Cargo.lock", walls) == "orchestrator"
