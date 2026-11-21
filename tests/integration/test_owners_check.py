import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from owner_problems import owner_problems  # noqa: E402  (scripts/ is put on the path above)
from owners_check import main  # noqa: E402


@pytest.mark.parametrize(
    "files, expected",
    [
        (["missing.py"], [("missing.py", ())]),
        (["pkg/deep/a.py"], [("pkg/deep/a.py", ("zeta", "alpha"))]),
        (["orchestrator/a.py"], []),
        (["bin/land_v55/x/y.py", "bin/land_v55/session/a.py"],
         [("bin/land_v55/session/a.py", ())]),
        (["v2/sub/a.py"], []),
        (["shared/a.py"], [("shared/a.py", ("orchestrator", "zeta"))]),
        (["z-missing", "pkg/deep/a.py", "a-missing"],
         [("a-missing", ()), ("pkg/deep/a.py", ("zeta", "alpha")), ("z-missing", ())]),
        (["pkg", "v2", "single.py"], []),
    ],
)
def test_owner_problems(files, expected):
    manifest = {
        "orchestrator_owns": ["orchestrator", "shared"],
        "lanes": [
            {"name": "zeta", "path": "/v2/", "owns": ["/pkg/", "/shared/", "single.py"]},
            {"name": "alpha", "path": ".", "owns": ["pkg/deep/*.py", "bin/land_v55/[!s]*"]},
            {"name": "empty", "path": "", "owns": []},
        ],
    }
    assert owner_problems(manifest, files) == expected


@pytest.mark.parametrize(
    "files, expected_code, expected_output",
    [
        (["v2/a.py", "orchestrator/a.py", "solo.py"], 0,
         "owners_check: 3 files, 0 unowned, 0 owned twice\n"),
        (["missing.py", "pkg/deep/a.py", "solo.py"], 1,
         "UNOWNED missing.py\n"
         "OWNED-TWICE pkg/deep/a.py zeta,alpha\n"
         "owners_check: 3 files, 1 unowned, 1 owned twice\n"),
    ],
)
def test_main(tmp_path, capsys, files, expected_code, expected_output):
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        'orchestrator_owns = ["orchestrator"]\n'
        '[[lanes]]\nname = "zeta"\npath = "v2"\nowns = ["pkg", "solo.py"]\n'
        '[[lanes]]\nname = "alpha"\npath = "."\nowns = ["pkg/deep/*.py"]\n'
    )
    assert main(["--manifest", str(manifest), "--repo", str(tmp_path)], files=files) == expected_code
    assert capsys.readouterr().out == expected_output
